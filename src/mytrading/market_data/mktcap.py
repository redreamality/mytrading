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


MktcapSource = Literal["cache", "akshare"]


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

    # fetch via akshare
    import akshare as ak

    last_err: BaseException | None = None
    for attempt in range(1, 4):
        try:
            raw = ak.stock_zh_a_spot_em()
            break
        except Exception as e:
            last_err = e
            backoff = random.uniform(1, 3) * attempt
            time.sleep(backoff)
    else:
        raise RuntimeError("akshare failed to fetch mktcap snapshot after 3 attempts") from last_err

    df = raw[["代码", "总市值", "名称"]].rename(columns={"代码": "code", "总市值": "mktcap", "名称": "name"})
    df = _standardize_mktcap_df(df)

    ensure_dir(target.parent)
    df.to_csv(target, index=False, encoding="utf-8-sig")

    prov.record(
        f"snapshots/cn-equity/mktcap/{yyyymmdd}",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
        },
    )

    return df, yyyymmdd, "akshare"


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

