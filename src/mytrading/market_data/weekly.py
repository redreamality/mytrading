"""Weekly kline data fetching module.

Fetches weekly OHLCV data for CN equities.
Primary source: mootdx bars(frequency=5)
Fallback: Aggregate from daily data
"""
from __future__ import annotations

import datetime as dt
import threading
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths, normalize_adjust, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso
from mytrading.market_data.schema import KLINE_COLUMNS, standardize_kline_df


WeeklySource = Literal["cache", "mootdx", "daily_agg"]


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


def to_yyyymmdd(d: dt.date) -> str:
    return d.strftime("%Y%m%d")


def _read_weekly_csv(path) -> pd.DataFrame:
    return standardize_kline_df(pd.read_csv(path, encoding="utf-8-sig"))


def _write_weekly_csv(path, df: pd.DataFrame) -> None:
    ensure_dir(path.parent)
    df.to_csv(path, index=False, encoding="utf-8-sig")


_mootdx_thread_local = threading.local()


def _mootdx_client():
    """Get thread-local mootdx client."""
    from mootdx.quotes import Quotes

    client = getattr(_mootdx_thread_local, "client", None)
    if client is None:
        client = Quotes.factory(market="std")
        _mootdx_thread_local.client = client
    return client


def _fetch_weekly_mootdx(
    *, code: str, start: str, end: str, adjust: str
) -> pd.DataFrame:
    """Fetch weekly kline from mootdx.

    Args:
        code: Stock code (6 digits)
        start: Start date (YYYYMMDD)
        end: End date (YYYYMMDD)
        adjust: Adjustment type (qfq, hfq, none)

    Returns:
        DataFrame with weekly OHLCV data
    """
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)

    start_ts = pd.to_datetime(start, format="%Y%m%d")
    end_ts = pd.to_datetime(end, format="%Y%m%d")

    client = _mootdx_client()

    # frequency=5 is weekly in mootdx
    mootdx_adjust = None if adjust == "none" else adjust
    df = client.bars(symbol=code, frequency=5, adjust=mootdx_adjust)

    if df is None or len(df) == 0:
        return pd.DataFrame()

    df = df.rename(
        columns={
            "datetime": "date",
            "vol": "volume",
        }
    )
    df = df.loc[:, ~df.columns.duplicated()]
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df = df[(df["date"] >= start_ts) & (df["date"] <= end_ts)].copy()
    df = df.rename(columns={"date": "datetime"})
    df = standardize_kline_df(df)
    return df


def aggregate_daily_to_weekly(daily_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily kline data to weekly.

    Weekly bars use Friday as the week-end date.
    OHLCV aggregation:
    - Open: first open of the week
    - High: max high of the week
    - Low: min low of the week
    - Close: last close of the week
    - Volume: sum of volumes

    Args:
        daily_df: DataFrame with daily OHLCV data (must have 'date' column)

    Returns:
        DataFrame with weekly OHLCV data
    """
    if daily_df.empty:
        return pd.DataFrame(columns=KLINE_COLUMNS)

    df = daily_df.copy()

    # Ensure date is datetime for resampling
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date").sort_index()

    # Resample to weekly (W-FRI means week ending on Friday)
    weekly = df.resample("W-FRI").agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    })

    # Drop weeks with no data
    weekly = weekly.dropna(subset=["close"])

    # Reset index and convert date back
    weekly = weekly.reset_index()
    weekly["date"] = weekly["date"].dt.date

    return weekly[KLINE_COLUMNS]


def fetch_weekly_kline(
    *,
    code: str,
    start: str,
    end: str,
    adjust: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
    use_daily_fallback: bool = True,
) -> tuple[pd.DataFrame, WeeklySource]:
    """Fetch weekly kline data for a stock.

    Priority: cache > mootdx > daily aggregation

    Args:
        code: Stock code (6 digits)
        start: Start date (YYYY-MM-DD, YYYYMMDD, or "today")
        end: End date (YYYY-MM-DD, YYYYMMDD, or "today")
        adjust: Adjustment type (qfq, hfq, none)
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache
        use_daily_fallback: If True, aggregate from daily data if mootdx fails

    Returns:
        Tuple of (DataFrame with weekly OHLCV, source)
    """
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)

    start_d = parse_date(start)
    end_d = parse_date(end)
    start_ymd = to_yyyymmdd(start_d)
    end_ymd = to_yyyymmdd(end_d)

    cache_path = paths.kline_week_path(code=code, adjust=adjust)

    # Check cache
    if cache_path.exists() and not force_refresh:
        df = _read_weekly_csv(cache_path)
        if not df.empty:
            max_date = df["date"].max()
            if isinstance(max_date, dt.date) and max_date >= end_d:
                filtered = df[(df["date"] >= start_d) & (df["date"] <= end_d)]
                return filtered.reset_index(drop=True), "cache"

    # 1) Try mootdx weekly bars
    df = pd.DataFrame()
    src: WeeklySource | None = None

    try:
        df = _fetch_weekly_mootdx(code=code, start=start_ymd, end=end_ymd, adjust=adjust)
        if not df.empty:
            src = "mootdx"
    except Exception:
        df = pd.DataFrame()

    # 2) Fallback: aggregate from daily data
    if df.empty and use_daily_fallback:
        daily_path = paths.kline_day_path(code=code, adjust=adjust)
        if daily_path.exists():
            try:
                daily_df = standardize_kline_df(pd.read_csv(daily_path, encoding="utf-8-sig"))
                if not daily_df.empty:
                    df = aggregate_daily_to_weekly(daily_df)
                    if not df.empty:
                        src = "daily_agg"
            except Exception:
                pass

    if df.empty or src is None:
        raise ValueError(f"Failed to fetch weekly kline for {code}")

    # Filter by date range
    df = df[(df["date"] >= start_d) & (df["date"] <= end_d)].reset_index(drop=True)

    # Save to cache
    _write_weekly_csv(cache_path, df)

    # Record provenance
    prov.record(
        f"kline/cn-equity/week/{adjust}/{code}",
        {
            "source": src,
            "fetched_at_utc": utc_now_iso(),
            "requested_start": str(start_d),
            "requested_end": str(end_d),
            "rows": int(len(df)),
            "min_date": str(df["date"].min()) if not df.empty else None,
            "max_date": str(df["date"].max()) if not df.empty else None,
        },
    )

    return df, src


@dataclass(frozen=True)
class FetchWeeklyResult:
    """Result of fetching weekly kline for one stock."""
    code: str
    ok: bool
    source: WeeklySource | None
    reason: str


def fetch_weekly_batch(
    *,
    codes: list[str],
    start: str,
    end: str,
    adjust: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
    use_daily_fallback: bool = True,
) -> tuple[list[FetchWeeklyResult], list[str]]:
    """Fetch weekly kline for multiple stocks.

    Args:
        codes: List of stock codes
        start: Start date
        end: End date
        adjust: Adjustment type
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache
        use_daily_fallback: If True, aggregate from daily if mootdx fails

    Returns:
        Tuple of (list of results, list of failed codes)
    """
    codes = [normalize_cn_equity_code(c) for c in codes]
    results: list[FetchWeeklyResult] = []
    failed: list[str] = []

    for code in codes:
        try:
            df, src = fetch_weekly_kline(
                code=code,
                start=start,
                end=end,
                adjust=adjust,
                paths=paths,
                prov=prov,
                force_refresh=force_refresh,
                use_daily_fallback=use_daily_fallback,
            )
            results.append(FetchWeeklyResult(code=code, ok=True, source=src, reason="ok"))
        except Exception as e:
            results.append(FetchWeeklyResult(code=code, ok=False, source=None, reason=str(e)))
            failed.append(code)

    return results, failed
