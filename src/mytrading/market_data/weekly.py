"""Weekly kline fetching: mootdx bars(frequency=5) → daily aggregation fallback."""
from __future__ import annotations

import datetime as dt
import threading
from typing import Literal

import pandas as pd

from mytrading.market_data.csv_io import read_csv, write_csv
from mytrading.market_data.date_utils import parse_date, to_yyyymmdd
from mytrading.market_data.paths import MarketDataPaths, normalize_adjust, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso
from mytrading.market_data.schema import KLINE_COLUMNS, standardize_kline_df


WeeklySource = Literal["cache", "mootdx", "daily_agg"]


def _read_weekly_csv(path) -> pd.DataFrame:
    return standardize_kline_df(read_csv(path))


def _write_weekly_csv(path, df: pd.DataFrame) -> None:
    write_csv(path, df)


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
    """Fetch weekly kline from mootdx."""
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
    """Aggregate daily OHLCV to weekly bars (week ending Friday)."""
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
    """Fetch weekly kline. Priority: cache > mootdx > daily aggregation."""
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
