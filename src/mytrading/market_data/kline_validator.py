# ABOUTME: K 线数据质量检查和缓存一致性校验，支持指数扩大采样定位不一致边界。
from __future__ import annotations

import datetime as dt

import pandas as pd

from mytrading.market_data.date_utils import to_yyyymmdd
from mytrading.market_data.schema import KLINE_COLUMNS


def check_kline_quality(df: pd.DataFrame, *, max_null_ratio: float) -> tuple[bool, str]:
    if df.empty:
        return False, "empty"
    for c in KLINE_COLUMNS:
        if c not in df.columns:
            return False, f"missing column {c}"
    total = len(df)
    for c in ["open", "high", "low", "close", "volume"]:
        null_ratio = float(df[c].isna().sum()) / float(total)
        if null_ratio > max_null_ratio:
            return False, f"{c} null ratio {null_ratio:.1%} > {max_null_ratio:.1%}"
    return True, "ok"


def _find_mismatch_dates(
    cached_df: pd.DataFrame, sample_df: pd.DataFrame, tolerance: float
) -> list[dt.date]:
    """逐天比对 cached_df 与 sample_df 的 close 价格，返回不一致的日期列表。"""
    mismatched: list[dt.date] = []
    for _, row in sample_df.iterrows():
        sample_date = row["date"]
        sample_close = row["close"]

        if pd.isna(sample_close) or sample_close <= 0:
            continue

        cached_row = cached_df[cached_df["date"] == sample_date]
        if cached_row.empty:
            continue

        cached_close = cached_row["close"].iloc[0]
        if pd.isna(cached_close) or cached_close <= 0:
            continue

        rel_error = abs(sample_close - cached_close) / sample_close
        if rel_error > tolerance:
            if isinstance(sample_date, dt.date):
                mismatched.append(sample_date)
            else:
                try:
                    mismatched.append(pd.to_datetime(sample_date).date())
                except Exception:
                    pass
    return mismatched


def verify_cache_consistency(
    *,
    code: str,
    cached_df: pd.DataFrame,
    adjust: str,
    sample_days: int = 3,
    tolerance: float = 0.01,
    fetch_mootdx_fn=None,
    fetch_akshare_fn=None,
) -> tuple[bool, str, pd.DataFrame | None]:
    """
    校验缓存数据与数据源的一致性。

    抓取最近 sample_days 天的数据，与缓存比对 close 价格。
    如果差异超过 tolerance（相对误差），则认为不一致。
    """
    if cached_df.empty or "date" not in cached_df.columns:
        return True, "cache empty, skip verify", None

    cached_df = cached_df.sort_values("date")
    last_date = cached_df["date"].max()
    if not isinstance(last_date, dt.date):
        try:
            last_date = pd.to_datetime(last_date).date()
        except Exception:
            return True, "cannot parse last date", None

    sample_start = last_date - dt.timedelta(days=sample_days + 5)
    sample_start_ymd = to_yyyymmdd(sample_start)
    sample_end_ymd = to_yyyymmdd(last_date)

    # Use injected fetch functions or import defaults
    if fetch_mootdx_fn is None:
        from mytrading.market_data.kline_sources import fetch_kline_mootdx
        fetch_mootdx_fn = fetch_kline_mootdx
    if fetch_akshare_fn is None:
        from mytrading.market_data.kline_sources import fetch_kline_akshare
        fetch_akshare_fn = fetch_kline_akshare

    sample_df: pd.DataFrame | None = None
    try:
        sample_df = fetch_mootdx_fn(code=code, start=sample_start_ymd, end=sample_end_ymd, adjust=adjust)
    except Exception:
        pass

    if sample_df is None or sample_df.empty:
        try:
            sample_df = fetch_akshare_fn(code=code, start=sample_start_ymd, end=sample_end_ymd, adjust=adjust)
        except Exception:
            pass

    if sample_df is None or sample_df.empty:
        return True, "cannot fetch sample, skip verify", None

    sample_df = sample_df.sort_values("date")
    mismatches: list[str] = []

    for _, row in sample_df.tail(sample_days).iterrows():
        sample_date = row["date"]
        sample_close = row["close"]

        if pd.isna(sample_close) or sample_close <= 0:
            continue

        cached_row = cached_df[cached_df["date"] == sample_date]
        if cached_row.empty:
            continue

        cached_close = cached_row["close"].iloc[0]
        if pd.isna(cached_close) or cached_close <= 0:
            continue

        rel_error = abs(sample_close - cached_close) / sample_close
        if rel_error > tolerance:
            mismatches.append(
                f"{sample_date}: cache={cached_close:.2f} vs source={sample_close:.2f} (diff={rel_error:.2%})"
            )

    if mismatches:
        return False, f"inconsistent: {'; '.join(mismatches)}", sample_df

    return True, "consistent", sample_df


def find_inconsistency_boundary(
    *,
    code: str,
    cached_df: pd.DataFrame,
    adjust: str,
    tolerance: float = 0.01,
    max_expand_rounds: int = 5,
    fetch_mootdx_fn=None,
    fetch_akshare_fn=None,
) -> tuple[dt.date | None, pd.DataFrame | None]:
    """
    通过指数扩大采样范围，定位数据不一致的边界。
    """
    if cached_df.empty or "date" not in cached_df.columns:
        return None, None

    cached_df = cached_df.sort_values("date")
    last_date = cached_df["date"].max()
    if not isinstance(last_date, dt.date):
        try:
            last_date = pd.to_datetime(last_date).date()
        except Exception:
            return None, None

    last_sample_df: pd.DataFrame | None = None

    for round_num in range(max_expand_rounds):
        sample_days = 1 << round_num  # 1, 2, 4, 8, 16...

        is_consistent, reason, sample_df = verify_cache_consistency(
            code=code,
            cached_df=cached_df,
            adjust=adjust,
            sample_days=sample_days,
            tolerance=tolerance,
            fetch_mootdx_fn=fetch_mootdx_fn,
            fetch_akshare_fn=fetch_akshare_fn,
        )

        if sample_df is not None and not sample_df.empty:
            last_sample_df = sample_df

        if is_consistent:
            if last_sample_df is None or last_sample_df.empty:
                return None, None

            inconsistent_dates = _find_mismatch_dates(cached_df, last_sample_df, tolerance)
            if inconsistent_dates:
                return min(inconsistent_dates), last_sample_df
            return None, last_sample_df

    if last_sample_df is not None and not last_sample_df.empty:
        inconsistent_dates = _find_mismatch_dates(cached_df, last_sample_df, tolerance)
        if inconsistent_dates:
            return min(inconsistent_dates), last_sample_df

    return None, last_sample_df
