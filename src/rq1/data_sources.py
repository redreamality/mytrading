from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import pandas as pd

from rq1.cache import CachePaths, ProvenanceStore, utc_now_iso
from rq1.dates import parse_date
from rq1.io_utils import ensure_dir


IndexSource = Literal["cache", "mootdx", "akshare"]
SW1Source = Literal["cache", "mootdx", "akshare"]


def _to_date_series(dt: pd.Series) -> pd.Series:
    dt = pd.to_datetime(dt, errors="coerce")
    return dt.dt.date


def _standardize_ohlcv(df: pd.DataFrame, *, date_col: str) -> pd.DataFrame:
    df = df.copy()
    df["date"] = _to_date_series(df[date_col])
    cols = {
        "open": "open",
        "high": "high",
        "low": "low",
        "close": "close",
        "volume": "volume",
        "amount": "amount",
    }
    for src, dst in cols.items():
        if src in df.columns and dst not in df.columns:
            df[dst] = df[src]
    keep = [c for c in ["date", "open", "high", "low", "close", "volume", "amount"] if c in df.columns]
    df = df[keep].dropna(subset=["date", "close"]).drop_duplicates(subset=["date"]).sort_values("date")
    return df.reset_index(drop=True)


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig")


def _write_csv(path: Path, df: pd.DataFrame) -> None:
    ensure_dir(path.parent)
    df.to_csv(path, index=False, encoding="utf-8-sig")


@lru_cache(maxsize=1)
def _mootdx_std_quotes():
    from mootdx.quotes import Quotes

    return Quotes.factory(market="std")


_SW1_MOOTDX_SUPPORTED: bool | None = None


def _mootdx_supports_sw1() -> bool:
    global _SW1_MOOTDX_SUPPORTED
    if _SW1_MOOTDX_SUPPORTED is not None:
        return _SW1_MOOTDX_SUPPORTED
    try:
        df = _fetch_mootdx_index_daily(symbol="801010", start_d=date.today())
        _SW1_MOOTDX_SUPPORTED = df is not None and not df.empty
    except Exception:
        _SW1_MOOTDX_SUPPORTED = False
    return _SW1_MOOTDX_SUPPORTED


def _fetch_mootdx_index_daily(*, symbol: str, start_d: date) -> pd.DataFrame | None:
    q = _mootdx_std_quotes()
    all_parts: list[pd.DataFrame] = []
    start_pos = 0
    offset = 800
    while True:
        part = q.index_bars(symbol=symbol, frequency=9, start=start_pos, offset=offset)
        if part is None or len(part) == 0:
            break
        if "datetime" not in part.columns:
            break
        part = part.copy()
        part["date"] = pd.to_datetime(part["datetime"], errors="coerce").dt.date
        part = part.rename(columns={"vol": "volume"})
        keep = [c for c in ["date", "open", "high", "low", "close", "volume"] if c in part.columns]
        part = part[keep]
        all_parts.append(part)

        min_date = part["date"].min()
        if isinstance(min_date, date) and min_date <= start_d:
            break

        if len(part) < offset:
            break
        start_pos += offset

    if not all_parts:
        return None

    df = pd.concat(all_parts, ignore_index=True)
    df = df.dropna(subset=["date", "close"]).drop_duplicates(subset=["date"]).sort_values("date")
    return df.reset_index(drop=True)


def fetch_sh000001_daily(
    *,
    cache: CachePaths,
    prov: ProvenanceStore,
    start: str,
    end: str,
    force_refresh: bool,
) -> tuple[pd.DataFrame, IndexSource]:
    """
    Fetch SH000001 daily data.

    Priority: cache > mootdx > akshare
    """
    start_d = parse_date(start)
    end_d = parse_date(end)

    cache_path = cache.index_dir / "sh000001.csv"
    if cache_path.exists() and not force_refresh:
        df = _standardize_ohlcv(_read_csv(cache_path), date_col="date")
        if not df.empty and df["date"].max() >= end_d:
            return df[(df["date"] >= start_d) & (df["date"] <= end_d)].reset_index(drop=True), "cache"

    # 1) mootdx
    try:
        df = _fetch_mootdx_index_daily(symbol="000001", start_d=start_d)
        if df is not None and not df.empty:
            _write_csv(cache_path, df)
            prov.record(
                "index/sh000001",
                {
                    "source": "mootdx",
                    "fetched_at_utc": utc_now_iso(),
                    "rows": int(len(df)),
                    "min_date": str(df["date"].min()),
                    "max_date": str(df["date"].max()),
                },
            )
            df = df[(df["date"] >= start_d) & (df["date"] <= end_d)].reset_index(drop=True)
            return df, "mootdx"
    except Exception:
        pass

    # 2) akshare fallback
    import akshare as ak

    raw = ak.stock_zh_index_daily(symbol="sh000001")
    raw = raw.rename(
        columns={
            "日期": "date",
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "成交量": "volume",
        }
    )
    df = _standardize_ohlcv(raw, date_col="date")
    _write_csv(cache_path, df)
    prov.record(
        "index/sh000001",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
            "min_date": str(df["date"].min()),
            "max_date": str(df["date"].max()),
        },
    )
    df = df[(df["date"] >= start_d) & (df["date"] <= end_d)].reset_index(drop=True)
    return df, "akshare"


@dataclass(frozen=True)
class SW1Industry:
    code: str  # e.g. 801010
    name: str  # e.g. 农林牧渔


def fetch_sw1_industries(
    *, cache: CachePaths, prov: ProvenanceStore, force_refresh: bool
) -> tuple[list[SW1Industry], SW1Source]:
    cache_path = cache.sw1_dir / "sw1_list.csv"
    if cache_path.exists() and not force_refresh:
        df = _read_csv(cache_path)
        if {"code", "name"}.issubset(df.columns):
            items = [SW1Industry(code=str(r["code"]), name=str(r["name"])) for _, r in df.iterrows()]
            return items, "cache"

    import akshare as ak

    raw = ak.sw_index_first_info()
    raw = raw.rename(columns={"行业代码": "code", "行业名称": "name"})
    raw["code"] = raw["code"].astype(str).str.replace(".SI", "", regex=False)
    df = raw[["code", "name"]].drop_duplicates().sort_values("code").reset_index(drop=True)
    _write_csv(cache_path, df)
    prov.record(
        "industry/sw1/list",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
        },
    )
    items = [SW1Industry(code=str(r["code"]), name=str(r["name"])) for _, r in df.iterrows()]
    return items, "akshare"


def fetch_sw1_daily(
    *,
    cache: CachePaths,
    prov: ProvenanceStore,
    industry: SW1Industry,
    start: str,
    end: str,
    force_refresh: bool,
) -> tuple[pd.DataFrame, SW1Source]:
    start_d = parse_date(start)
    end_d = parse_date(end)

    cache_path = cache.sw1_daily_dir / f"{industry.code}.csv"
    if cache_path.exists() and not force_refresh:
        df = _standardize_ohlcv(_read_csv(cache_path), date_col="date")
        if not df.empty and df["date"].max() >= end_d:
            return df[(df["date"] >= start_d) & (df["date"] <= end_d)].reset_index(drop=True), "cache"

    # 1) mootdx (best-effort; SW1 indices may be unavailable in TDX)
    if _mootdx_supports_sw1():
        try:
            df = _fetch_mootdx_index_daily(symbol=industry.code, start_d=start_d)
            if df is not None and not df.empty:
                _write_csv(cache_path, df)
                prov.record(
                    f"industry/sw1/daily/{industry.code}",
                    {
                        "source": "mootdx",
                        "fetched_at_utc": utc_now_iso(),
                        "rows": int(len(df)),
                        "min_date": str(df["date"].min()),
                        "max_date": str(df["date"].max()),
                    },
                )
                df = df[(df["date"] >= start_d) & (df["date"] <= end_d)].reset_index(drop=True)
                return df, "mootdx"
        except Exception:
            pass

    # 2) akshare fallback
    import akshare as ak

    raw = ak.index_hist_sw(symbol=industry.code, period="day")
    raw = raw.rename(
        columns={
            "日期": "date",
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "成交量": "volume",
            "成交额": "amount",
        }
    )
    df = _standardize_ohlcv(raw, date_col="date")
    _write_csv(cache_path, df)
    prov.record(
        f"industry/sw1/daily/{industry.code}",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
            "min_date": str(df["date"].min()) if not df.empty else None,
            "max_date": str(df["date"].max()) if not df.empty else None,
        },
    )
    df = df[(df["date"] >= start_d) & (df["date"] <= end_d)].reset_index(drop=True)
    return df, "akshare"
