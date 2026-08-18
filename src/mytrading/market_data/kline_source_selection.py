# ABOUTME: K 线数据源选择，确保所选源覆盖请求结束日期。
from __future__ import annotations

import datetime as dt
from typing import Literal

import pandas as pd

from mytrading.market_data.kline_sources import fetch_kline_akshare, fetch_kline_mootdx, fetch_kline_sina_daily

KlineSourceName = Literal["mootdx", "akshare"]


def max_kline_date(df: pd.DataFrame) -> dt.date | None:
    if df.empty or "date" not in df.columns:
        return None
    max_date = pd.to_datetime(df["date"], errors="coerce").max()
    if pd.isna(max_date):
        return None
    return max_date.date()


def fetch_covering_end(
    *,
    code: str,
    start: str,
    end: str,
    adjust: str,
    end_date: dt.date,
    skip_mootdx: bool = False,
) -> tuple[pd.DataFrame, KlineSourceName | None, str]:
    stale_reasons: list[str] = []
    source_calls = []
    if not skip_mootdx:
        source_calls.append(("mootdx", fetch_kline_mootdx))
    if skip_mootdx and (end_date - pd.to_datetime(start, format="%Y%m%d").date()).days <= 7:
        source_calls.append(("akshare", fetch_kline_sina_daily))
    source_calls.append(("akshare", fetch_kline_akshare))

    for source, fetcher in source_calls:
        try:
            candidate = fetcher(code=code, start=start, end=end, adjust=adjust)
        except Exception as e:
            stale_reasons.append(f"{source} error={e}")
            continue
        last_date = max_kline_date(candidate)
        if last_date is not None and last_date >= end_date:
            return candidate, source, ""
        if last_date is not None:
            stale_reasons.append(f"{source} max_date={last_date}")

    detail = "; ".join(stale_reasons) if stale_reasons else "fetch returned empty"
    return pd.DataFrame(), None, detail


def source_covers_end(
    *,
    code: str,
    start: str,
    end: str,
    adjust: str,
    end_date: dt.date,
) -> bool:
    try:
        return (max_kline_date(fetch_kline_mootdx(code=code, start=start, end=end, adjust=adjust)) or dt.date.min) >= end_date
    except Exception:
        return False
