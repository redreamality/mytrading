from __future__ import annotations

import datetime as dt
import random
import time
from pathlib import Path
from typing import Literal

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


MktcapSource = Literal["cache", "akshare", "datacenter"]


def _today_yyyymmdd() -> str:
    return dt.date.today().strftime("%Y%m%d")


def _find_recent_mktcap_file(paths: MarketDataPaths, *, max_age_days: int) -> Path | None:
    if not paths.mktcap_dir.exists():
        return None

    cutoff = dt.date.today() - dt.timedelta(days=max_age_days)
    candidates = sorted(paths.mktcap_dir.glob("mktcap_*.csv"), reverse=True)
    for p in candidates:
        try:
            date_str = p.stem.replace("mktcap_", "")
            file_date = dt.datetime.strptime(date_str, "%Y%m%d").date()
            if file_date >= cutoff:
                return p
        except Exception:
            continue
    return None


def _standardize_mktcap_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "code" not in df.columns or "mktcap" not in df.columns:
        raise ValueError("mktcap df must have columns: code, mktcap")
    df["code"] = df["code"].astype(str).map(normalize_cn_equity_code)
    df["mktcap"] = pd.to_numeric(df["mktcap"], errors="coerce")
    if "name" in df.columns:
        df["name"] = df["name"].astype(str)
    df = df.dropna(subset=["code", "mktcap"]).drop_duplicates(subset=["code"]).reset_index(drop=True)
    return df


def _fetch_mktcap_akshare() -> tuple[pd.DataFrame | None, MktcapSource]:
    """通过 akshare (push2.eastmoney.com) 获取全 A 股市值快照。"""
    import akshare as ak

    for attempt in range(1, 4):
        try:
            raw = ak.stock_zh_a_spot_em()
            df = raw[["代码", "总市值", "名称"]].rename(
                columns={"代码": "code", "总市值": "mktcap", "名称": "name"}
            )
            return df, "akshare"
        except Exception:
            backoff = random.uniform(1, 3) * attempt
            time.sleep(backoff)
    return None, "akshare"


def _fetch_mktcap_datacenter() -> tuple[pd.DataFrame | None, MktcapSource]:
    """通过 datacenter-web.eastmoney.com 获取全 A 股市值快照（备用源）。

    该接口不走 push2 域名，可绕过 TLS 指纹检测导致的连接失败。
    按最近交易日过滤，约 5000+ 条，分页约 11 页即可拉完。
    """
    import requests

    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    headers = {"User-Agent": "Mozilla/5.0"}
    all_rows: list[dict] = []

    try:
        # 先查询最近交易日
        probe = requests.get(
            url,
            params={
                "reportName": "RPT_VALUEANALYSIS_DET",
                "columns": "TRADE_DATE",
                "pageSize": 1,
                "pageNumber": 1,
                "sortColumns": "TRADE_DATE",
                "sortTypes": -1,
            },
            headers=headers,
            timeout=15,
        )
        probe.raise_for_status()
        latest_date = probe.json()["result"]["data"][0]["TRADE_DATE"][:10]

        page = 1
        while True:
            params = {
                "reportName": "RPT_VALUEANALYSIS_DET",
                "columns": "SECURITY_CODE,SECURITY_NAME_ABBR,TOTAL_MARKET_CAP",
                "pageSize": 500,
                "pageNumber": page,
                "sortColumns": "TOTAL_MARKET_CAP",
                "sortTypes": -1,
                "filter": f"(TRADE_DATE='{latest_date}')",
            }
            r = requests.get(url, params=params, headers=headers, timeout=30)
            r.raise_for_status()
            data = r.json()
            rows = data.get("result", {}).get("data", [])
            if not rows:
                break
            all_rows.extend(rows)
            total_count = data.get("result", {}).get("count", 0)
            if len(all_rows) >= total_count:
                break
            page += 1
            time.sleep(0.2)

        if not all_rows:
            return None, "datacenter"

        df = pd.DataFrame(all_rows)
        df = df.rename(columns={
            "SECURITY_CODE": "code",
            "SECURITY_NAME_ABBR": "name",
            "TOTAL_MARKET_CAP": "mktcap",
        })
        df = df.drop_duplicates(subset=["code"], keep="first")
        return df[["code", "name", "mktcap"]], "datacenter"
    except Exception:
        return None, "datacenter"


def fetch_mktcap_snapshot(
    *,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    snapshot_date: str | None,
    skip_if_recent: bool,
    max_age_days: int,
    force_refresh: bool,
) -> tuple[pd.DataFrame, str, MktcapSource]:
    """
    Fetch CN equity market cap snapshot and persist to data_root.

    Note: mktcap snapshot currently uses akshare only (cache-first).
    """
    yyyymmdd = snapshot_date.strip() if snapshot_date else _today_yyyymmdd()
    if yyyymmdd.lower() == "today":
        yyyymmdd = _today_yyyymmdd()
    if not (len(yyyymmdd) == 8 and yyyymmdd.isdigit()):
        raise ValueError("snapshot_date must be YYYYMMDD or 'today'")

    # cache-first
    target = paths.mktcap_snapshot_path(yyyymmdd=yyyymmdd)
    if not force_refresh:
        if target.exists():
            df = _standardize_mktcap_df(pd.read_csv(target))
            return df, yyyymmdd, "cache"
        if skip_if_recent:
            recent = _find_recent_mktcap_file(paths, max_age_days=max_age_days)
            if recent is not None and recent.exists():
                df = _standardize_mktcap_df(pd.read_csv(recent))
                used = recent.stem.replace("mktcap_", "")
                return df, used, "cache"

    # fetch via akshare (primary) → datacenter-web (fallback)
    df, source = _fetch_mktcap_akshare()
    if df is None:
        df, source = _fetch_mktcap_datacenter()
    if df is None:
        raise RuntimeError("All mktcap sources failed (akshare + datacenter)")

    df = _standardize_mktcap_df(df)

    ensure_dir(target.parent)
    df.to_csv(target, index=False, encoding="utf-8-sig")

    prov.record(
        f"snapshots/cn-equity/mktcap/{yyyymmdd}",
        {
            "source": source,
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
        },
    )

    return df, yyyymmdd, source


def build_universe_from_mktcap(
    *,
    mktcap: pd.DataFrame,
    min_mktcap: float,
    max_mktcap: float,
    exclude_gem_star_bj: bool,
) -> list[str]:
    df = _standardize_mktcap_df(mktcap)
    df = df[(df["mktcap"] >= float(min_mktcap)) & (df["mktcap"] <= float(max_mktcap))].copy()

    if exclude_gem_star_bj:
        def _is_excluded(code: str) -> bool:
            return code.startswith(("30", "68", "8", "4"))

        df = df[~df["code"].map(_is_excluded)]

    return sorted(df["code"].astype(str).tolist())

