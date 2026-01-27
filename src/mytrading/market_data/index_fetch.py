"""Index data fetching module.

Fetches daily OHLCV data for major market indices:
- Shanghai: sh000001 (上证指数), sh000016 (上证50), etc.
- Shenzhen: sz399001 (深证成指), sz399006 (创业板指), etc.

Data sources: mootdx (primary) → akshare (fallback)
"""
from __future__ import annotations

import datetime as dt
from functools import lru_cache
from typing import Literal

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths, normalize_index_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


IndexSource = Literal["cache", "mootdx", "akshare"]


def parse_date(value: str) -> dt.date:
    """Parse date string to date object."""
    s = str(value).strip()
    if not s:
        raise ValueError("date is empty")
    if s.lower() == "today":
        return dt.date.today()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError("date must be YYYY-MM-DD, YYYYMMDD, or 'today'")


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
    return pd.read_csv(path, encoding="utf-8-sig")


def _write_index_csv(path, df: pd.DataFrame) -> None:
    ensure_dir(path.parent)
    df.to_csv(path, index=False, encoding="utf-8-sig")


@lru_cache(maxsize=1)
def _mootdx_std_quotes():
    """Get cached mootdx Quotes client."""
    from mootdx.quotes import Quotes
    return Quotes.factory(market="std")


def _fetch_mootdx_index_daily(*, symbol: str, start_d: dt.date) -> pd.DataFrame | None:
    """Fetch index daily data from mootdx with pagination.

    Args:
        symbol: Index symbol (6 digits, e.g., "000001" for 上证指数)
        start_d: Start date to fetch from

    Returns:
        DataFrame with OHLCV data or None if failed
    """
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


def _fetch_akshare_index_daily(*, code: str, start_d: dt.date, end_d: dt.date) -> pd.DataFrame | None:
    """Fetch index daily data from akshare.

    Args:
        code: Full index code (e.g., "sh000001")
        start_d: Start date
        end_d: End date

    Returns:
        DataFrame with OHLCV data or None if failed
    """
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
    """Fetch index daily OHLCV data.

    Priority: cache > mootdx > akshare

    Args:
        code: Index code (e.g., "sh000001", "sz399001", or just "000001")
        start: Start date (YYYY-MM-DD, YYYYMMDD, or "today")
        end: End date (YYYY-MM-DD, YYYYMMDD, or "today")
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache and re-fetch

    Returns:
        Tuple of (DataFrame with OHLCV data, source)
    """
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

    # 2) Fallback to akshare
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


# Common index codes for convenience
COMMON_INDICES = {
    "sh000001": "上证指数",
    "sh000016": "上证50",
    "sh000300": "沪深300",
    "sh000905": "中证500",
    "sz399001": "深证成指",
    "sz399006": "创业板指",
    "sz399673": "创业板50",
}


def fetch_common_indices(
    *,
    start: str,
    end: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
    codes: list[str] | None = None,
) -> dict[str, tuple[pd.DataFrame, IndexSource]]:
    """Fetch multiple common indices.

    Args:
        start: Start date
        end: End date
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache
        codes: Optional list of specific codes to fetch.
               If None, fetches all COMMON_INDICES.

    Returns:
        Dict mapping code to (DataFrame, source) tuple
    """
    if codes is None:
        codes = list(COMMON_INDICES.keys())

    results = {}
    for code in codes:
        try:
            df, src = fetch_index_daily(
                code=code,
                start=start,
                end=end,
                paths=paths,
                prov=prov,
                force_refresh=force_refresh,
            )
            results[code] = (df, src)
        except Exception as e:
            print(f"Warning: Failed to fetch {code}: {e}")

    return results
