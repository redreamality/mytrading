# ABOUTME: SuperB1 策略的单元检查（当日约束、跌幅、t_m 搜索、知行位置、J 极低），
# 与原 super_b1.py _passes_filters 逐项语义对齐，供 super_b1_precompute 调用。
"""SuperB1 单元检查"""
from __future__ import annotations

from datetime import date

import numpy as np


# 与 indicators.filters.passes_day_constraints_today 默认值保持一致
_DAY_PCT_LIMIT = 0.02
_DAY_AMP_LIMIT = 0.07


def check_today_constraints(
    close: np.ndarray, high: np.ndarray, low: np.ndarray, idx: int,
) -> bool:
    if idx < 1:
        return False
    close_today = float(close[idx])
    close_yest = float(close[idx - 1])
    high_today = float(high[idx])
    low_today = float(low[idx])
    if close_yest <= 0 or low_today <= 0:
        return False
    pct_chg = abs(close_today / close_yest - 1.0)
    amplitude = (high_today - low_today) / low_today
    return pct_chg < _DAY_PCT_LIMIT and amplitude < _DAY_AMP_LIMIT


def check_today_drop(close: np.ndarray, idx: int, price_drop_pct: float) -> bool:
    if idx < 1:
        return False
    close_today = float(close[idx])
    close_prev = float(close[idx - 1])
    if close_prev <= 0:
        return False
    return (close_prev - close_today) / close_prev >= price_drop_pct


def find_tm_pos(
    dates_arr: np.ndarray,
    idx: int,
    lookback_n: int,
    bbi_dates_set: set[date],
    close: np.ndarray,
    close_vol_pct: float,
) -> int | None:
    """复制原 super_b1 的 t_m 搜索语义：从最旧候选日往新找，遇 segment<3 直接终止。"""
    start_pos = max(0, idx - lookback_n)
    for tm_pos in range(start_pos, idx):
        if dates_arr[tm_pos] not in bbi_dates_set:
            continue
        seg_len = idx - tm_pos
        if seg_len < 3:
            return None
        seg = close[tm_pos:idx]
        seg_low = float(seg.min())
        seg_high = float(seg.max())
        if seg_low <= 0 or (seg_high / seg_low - 1) > close_vol_pct:
            continue
        return tm_pos
    return None


def check_zx_at(
    zxdq: np.ndarray, zxdkx: np.ndarray, close: np.ndarray, pos: int,
    *,
    require_close_gt_long: bool,
    require_short_gt_long: bool,
) -> bool:
    if pos < 0 or pos >= len(zxdq):
        return False
    s = float(zxdq[pos])
    l_val = float(zxdkx[pos]) if not np.isnan(zxdkx[pos]) else float("nan")
    c = float(close[pos])
    if not np.isfinite(l_val) or not np.isfinite(s):
        return False
    if require_close_gt_long and not c > l_val:
        return False
    if require_short_gt_long and not s > l_val:
        return False
    return True


def check_j_extreme(
    j_vals: np.ndarray, idx: int, lookback_n: int,
    j_threshold: float, j_q_threshold: float,
) -> bool:
    j_today = float(j_vals[idx])
    if not np.isfinite(j_today):
        return False
    start = max(0, idx + 1 - lookback_n)
    j_window = j_vals[start: idx + 1]
    j_window_clean = j_window[~np.isnan(j_window)]
    if len(j_window_clean) == 0:
        return False
    j_q_val = float(np.quantile(j_window_clean, j_q_threshold))
    return j_today < j_threshold or j_today <= j_q_val
