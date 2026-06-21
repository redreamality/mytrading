# ABOUTME: bbi_short_long 的向量化 precompute，复用 bbi_kdj_precompute 的 BBI uptrend 前缀和工具。
"""bbi_short_long 预计算信号（O(N·T) 向量化）。"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.indicators import compute_bbi, compute_dif, compute_rsv
from mytrading.strategies.bbi_kdj_bbi_trend import (
    build_bbi_diff_prefix_sums,
    check_bbi_uptrend_prefix_sum,
)


def precompute_bbi_short_long_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    n_short: int,
    n_long: int,
    m: int,
    bbi_min_window: int,
    max_window: int,
    bbi_q_threshold: float,
    rsv_long_start_end_threshold: float,
    rsv_short_start_end_threshold: float,
    rsv_short_low_threshold: float,
    rsv_long_min_threshold: float,
) -> dict[str, list[date]]:
    if not trading_days:
        return {}
    day_set = set(trading_days)
    tail_len = max_window + 20
    signals: dict[str, list[date]] = {}

    for code, df in data.items():
        hits = _compute_one(
            df, day_set,
            n_short=n_short, n_long=n_long, m=m,
            bbi_min_window=bbi_min_window, max_window=max_window,
            bbi_q_threshold=bbi_q_threshold, tail_len=tail_len,
            rsv_long_start_end=rsv_long_start_end_threshold,
            rsv_short_start_end=rsv_short_start_end_threshold,
            rsv_short_low=rsv_short_low_threshold,
            rsv_long_min=rsv_long_min_threshold,
        )
        if hits:
            signals[code] = hits
    return signals


def _compute_one(
    df: pd.DataFrame, day_set: set[date], *,
    n_short: int, n_long: int, m: int,
    bbi_min_window: int, max_window: int, bbi_q_threshold: float, tail_len: int,
    rsv_long_start_end: float, rsv_short_start_end: float,
    rsv_short_low: float, rsv_long_min: float,
) -> list[date]:
    ordered = df.sort_values("date").reset_index(drop=True)
    if ordered.empty:
        return []
    dates_arr = _date_array(ordered["date"])
    bbi = compute_bbi(ordered).values
    rsv_short = compute_rsv(ordered, n_short).values
    rsv_long = compute_rsv(ordered, n_long).values
    dif = compute_dif(ordered).values

    cumsum_neg, cumsum_valid, first_valid_bbi = build_bbi_diff_prefix_sums(bbi)
    if first_valid_bbi < 0:
        return []

    hits: list[date] = []
    n = len(ordered)
    for idx in range(m - 1, n):
        day = dates_arr[idx]
        if day not in day_set:
            continue
        if not check_bbi_uptrend_prefix_sum(
            bbi=bbi, cumsum_neg=cumsum_neg, cumsum_valid=cumsum_valid,
            first_valid_bbi=first_valid_bbi, end=idx + 1,
            tail_len=tail_len, min_w=bbi_min_window, max_w=max_window,
            q_thr=bbi_q_threshold,
        ):
            continue
        win_long = rsv_long[idx - m + 1 : idx + 1]
        win_short = rsv_short[idx - m + 1 : idx + 1]
        if np.isnan(win_long).any() or np.isnan(win_short).any():
            continue
        if not (win_long[0] >= rsv_long_start_end and win_long[-1] >= rsv_long_start_end):
            continue
        if not (win_short[0] >= rsv_short_start_end and win_short[-1] >= rsv_short_start_end):
            continue
        if not (win_short < rsv_short_low).any():
            continue
        if win_long.min() < rsv_long_min:
            continue
        dif_today = dif[idx]
        if np.isnan(dif_today) or dif_today <= 0:
            continue
        hits.append(day)
    return hits


def _date_array(date_col: pd.Series) -> np.ndarray:
    if date_col.dtype == "object":
        return date_col.values
    return pd.to_datetime(date_col).dt.date.values
