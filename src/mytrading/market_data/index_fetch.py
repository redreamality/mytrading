"""Index daily OHLCV fetching: mootdx (primary) → akshare fallbacks."""
from __future__ import annotations

import json
import datetime as dt
from functools import lru_cache
import time
from typing import Literal
import warnings

import pandas as pd
import requests
from urllib3.exceptions import InsecureRequestWarning

from mytrading.market_data.csv_io import read_csv, write_csv
from mytrading.market_data.date_utils import parse_date
from mytrading.market_data.paths import MarketDataPaths, normalize_index_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


IndexSource = Literal["cache", "mootdx", "akshare", "akshare-em", "tencent"]


def _to_date_series(dt_series: pd.Series) -> pd.Series:
    """Convert datetime series to date series."""
    dt_series = pd.to_datetime(dt_series, errors="coerce")
    return dt_series.dt.date


def _standardize_index_df(df: pd.DataFrame, *, date_col: str) -> pd.DataFrame:
    """Standardize index DataFrame to common format."""
    df = df.copy()
    df["date"] = _to_date_series(df[date_col])

    # Rename columns if needed
    col_map = {
        "vol": "volume",
        "成交量": "volume",
        "成交额": "amount",
    }
    for src, dst in col_map.items():
        if src in df.columns and dst not in df.columns:
            df[dst] = df[src]

    # Select standard columns
    keep = [c for c in ["date", "open", "high", "low", "close", "volume", "amount"] if c in df.columns]
    df = df[keep].dropna(subset=["date", "close"]).drop_duplicates(subset=["date"]).sort_values("date")
    return df.reset_index(drop=True)


def _read_index_csv(path) -> pd.DataFrame:
    return read_csv(path)


def _write_index_csv(path, df: pd.DataFrame) -> None:
    if path.exists():
        # A refresh can cover only part of the cached history. Keep the fresh row on overlap.
        combined = pd.concat([df, _read_index_csv(path)], ignore_index=True)
        df = _standardize_index_df(combined, date_col="date")
    write_csv(path, df)


@lru_cache(maxsize=1)
def _mootdx_std_quotes():
    """Get cached mootdx Quotes client."""
    from mootdx.quotes import Quotes
    return Quotes.factory(market="std")


def _fetch_mootdx_index_daily(*, symbol: str, start_d: dt.date) -> pd.DataFrame | None:
    """Fetch index daily data from mootdx with pagination."""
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
        keep = [c for c in ["date", "open", "high", "low", "close", "volume", "amount"] if c in part.columns]
        part = part[keep]
        all_parts.append(part)

        min_date = part["date"].min()
        if isinstance(min_date, dt.date) and min_date <= start_d:
            break

        if len(part) < offset:
            break
        start_pos += offset

    if not all_parts:
        return None

    df = pd.concat(all_parts, ignore_index=True)
    df = df.dropna(subset=["date", "close"]).drop_duplicates(subset=["date"]).sort_values("date")
    return df.reset_index(drop=True)


def _fetch_akshare_index_daily_em(*, code: str, start_d: dt.date, end_d: dt.date) -> pd.DataFrame | None:
    """Fetch index daily data from akshare Eastmoney endpoint."""
    import akshare as ak

    start = start_d.strftime("%Y%m%d")
    end = end_d.strftime("%Y%m%d")
    for attempt in range(1, 5):
        try:
            raw = ak.stock_zh_index_daily_em(symbol=code, start_date=start, end_date=end)
        except Exception:
            raw = None
        if raw is not None and not raw.empty:
            df = _standardize_index_df(raw, date_col="date")
            df = df[(df["date"] >= start_d) & (df["date"] <= end_d)]
            if not df.empty:
                return df.reset_index(drop=True)
        if attempt < 4:
            time.sleep(1.5 * attempt)

    return None


def _fetch_tencent_index_daily(*, code: str, start_d: dt.date, end_d: dt.date) -> pd.DataFrame | None:
    """Fetch index daily data from Tencent direct K-line endpoint."""
    if not code.startswith(("sh", "sz")):
        return None

    url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
    params = {
        "_var": "kline_dayqfq",
        "param": f"{code},day,{start_d:%Y-%m-%d},{end_d:%Y-%m-%d},640,qfq",
        "r": "0.751892490072597",
    }

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://gu.qq.com/",
    })

    for attempt in range(1, 5):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", InsecureRequestWarning)
                resp = session.get(url, params=params, timeout=15, verify=False)
            resp.raise_for_status()
            raw = resp.text
            payload = raw[raw.find("=") + 1 :].strip()
            data = json.loads(payload)
            inner = (data.get("data") or {}).get(code) or {}
            rows = inner.get("day") or inner.get("qfqday") or []
            if not rows:
                continue
            df = pd.DataFrame(rows)
            if df.empty:
                continue
            df = df.iloc[:, :6]
            df.columns = ["date", "open", "close", "high", "low", "amount"]
            df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
            for column in ["open", "close", "high", "low", "amount"]:
                df[column] = pd.to_numeric(df[column], errors="coerce")
            df = df.dropna(subset=["date", "close"]).drop_duplicates(subset=["date"]).sort_values("date")
            df = df[(df["date"] >= start_d) & (df["date"] <= end_d)]
            if not df.empty:
                return df.reset_index(drop=True)
        except Exception:
            pass
        if attempt < 4:
            time.sleep(1.5 * attempt)
    return None


def _fetch_akshare_index_daily(*, code: str, start_d: dt.date, end_d: dt.date) -> pd.DataFrame | None:
    """Fetch index daily data from akshare legacy endpoint."""
    import akshare as ak

    try:
        raw = ak.stock_zh_index_daily(symbol=code)
    except Exception:
        return None

    if raw is None or raw.empty:
        return None

    # Rename Chinese columns
    col_map = {
        "日期": "date",
        "开盘": "open",
        "最高": "high",
        "最低": "low",
        "收盘": "close",
        "成交量": "volume",
    }
    raw = raw.rename(columns=col_map)
    df = _standardize_index_df(raw, date_col="date")

    # Filter by date range
    df = df[(df["date"] >= start_d) & (df["date"] <= end_d)]
    return df.reset_index(drop=True)


def fetch_index_daily(
    *,
    code: str,
    start: str,
    end: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
) -> tuple[pd.DataFrame, IndexSource]:
    """Fetch index daily OHLCV data. Priority: cache > mootdx > akshare."""
    code = normalize_index_code(code)
    start_d = parse_date(start)
    end_d = parse_date(end)

    cache_path = paths.index_path(code=code)

    # Check cache
    if cache_path.exists() and not force_refresh:
        df = _standardize_index_df(_read_index_csv(cache_path), date_col="date")
        if not df.empty and df["date"].max() >= end_d:
            filtered = df[(df["date"] >= start_d) & (df["date"] <= end_d)]
            return filtered.reset_index(drop=True), "cache"

    # Extract symbol (6 digits) for mootdx
    symbol = code[2:]  # Remove "sh" or "sz" prefix

    # 1) Try mootdx
    try:
        df = _fetch_mootdx_index_daily(symbol=symbol, start_d=start_d)
        if df is not None and not df.empty:
            _write_index_csv(cache_path, df)
            prov.record(
                f"index/{code}",
                {
                    "source": "mootdx",
                    "fetched_at_utc": utc_now_iso(),
                    "rows": int(len(df)),
                    "min_date": str(df["date"].min()),
                    "max_date": str(df["date"].max()),
                },
            )
            filtered = df[(df["date"] >= start_d) & (df["date"] <= end_d)]
            return filtered.reset_index(drop=True), "mootdx"
    except Exception:
        pass

    # 2) Fallback to akshare Eastmoney endpoint
    df = _fetch_akshare_index_daily_em(code=code, start_d=start_d, end_d=end_d)
    if df is not None and not df.empty:
        _write_index_csv(cache_path, df)
        prov.record(
            f"index/{code}",
            {
                "source": "akshare-em",
                "fetched_at_utc": utc_now_iso(),
                "rows": int(len(df)),
                "min_date": str(df["date"].min()) if not df.empty else None,
                "max_date": str(df["date"].max()) if not df.empty else None,
            },
        )
        return df, "akshare-em"

    # 3) Fallback to akshare legacy endpoint
    df = _fetch_tencent_index_daily(code=code, start_d=start_d, end_d=end_d)
    if df is not None and not df.empty:
        _write_index_csv(cache_path, df)
        prov.record(
            f"index/{code}",
            {
                "source": "tencent",
                "fetched_at_utc": utc_now_iso(),
                "rows": int(len(df)),
                "min_date": str(df["date"].min()) if not df.empty else None,
                "max_date": str(df["date"].max()) if not df.empty else None,
            },
        )
        return df, "tencent"

    # 4) Fallback to akshare legacy endpoint
    df = _fetch_akshare_index_daily(code=code, start_d=start_d, end_d=end_d)
    if df is None or df.empty:
        raise ValueError(f"Failed to fetch index data for {code}")

    _write_index_csv(cache_path, df)
    prov.record(
        f"index/{code}",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
            "min_date": str(df["date"].min()) if not df.empty else None,
            "max_date": str(df["date"].max()) if not df.empty else None,
        },
    )

    return df, "akshare"
