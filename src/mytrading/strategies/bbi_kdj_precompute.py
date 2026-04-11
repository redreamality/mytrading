# ABOUTME: BBI-KDJ 策略的 precompute_signals 预计算逻辑，从 bbi_kdj.py 提取。
# 基于前缀和的 O(1) BBI uptrend 检查，将逐日选股大幅提速。
"""BBI-KDJ 预计算信号"""
from __future__ import annotations
from datetime import date
import numpy as np
import pandas as pd
from mytrading.indicators import compute_bbi, compute_dif, compute_kdj


def precompute_bbi_kdj_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    bbi_min_window: int,
    max_window: int,
    bbi_q_threshold: float,
    j_threshold: float,
    j_q_threshold: float,
    price_range_pct: float,
) -> dict[str, list[date]]:
    """一次性预计算所有股票的 BBI-KDJ 信号（前缀和加速 BBI uptrend）。"""
    if not trading_days:
        return {}

    signals: dict[str, list[date]] = {}
    tail_len = max_window + 20

    for code, df in data.items():
        code_signals = _compute_single_stock(
            df,
            trading_days,
            bbi_min_window=bbi_min_window,
            max_window=max_window,
            bbi_q_threshold=bbi_q_threshold,
            j_threshold=j_threshold,
            j_q_threshold=j_q_threshold,
            price_range_pct=price_range_pct,
            tail_len=tail_len,
        )
        if code_signals:
            signals[code] = code_signals

    return signals


def _build_prefix_sums(bbi: np.ndarray):
    """构建 BBI 差分前缀和，返回 (cumsum_neg, cumsum_valid, first_valid_bbi)。"""
    bbi_diff = np.diff(bbi)
    nan_mask = np.isnan(bbi_diff)
    is_neg = (bbi_diff < 0).astype(np.float64)
    is_neg[nan_mask] = 0.0
    is_valid = (~nan_mask).astype(np.float64)
    cumsum_neg = np.empty(len(is_neg) + 1)
    cumsum_neg[0] = 0.0
    np.cumsum(is_neg, out=cumsum_neg[1:])
    cumsum_valid = np.empty(len(is_valid) + 1)
    cumsum_valid[0] = 0.0
    np.cumsum(is_valid, out=cumsum_valid[1:])
    bbi_notnan = ~np.isnan(bbi)
    first_valid = int(np.argmax(bbi_notnan)) if bbi_notnan.any() else -1
    return cumsum_neg, cumsum_valid, first_valid


def _compute_single_stock(
    df: pd.DataFrame, trading_days: list[date], *,
    bbi_min_window: int, max_window: int, bbi_q_threshold: float,
    j_threshold: float, j_q_threshold: float, price_range_pct: float,
    tail_len: int,
) -> list[date]:
    """预计算单只股票的信号日期列表。"""
    dates = df["date"].values if df["date"].dtype == "object" else pd.to_datetime(df["date"]).dt.date.values
    bbi = compute_bbi(df).values
    j_vals = compute_kdj(df)["J"].values
    dif_vals = compute_dif(df).values
    close_vals = df["close"].values

    cumsum_neg, cumsum_valid, first_valid_bbi = _build_prefix_sums(bbi)
    if first_valid_bbi < 0:
        return []

    code_signals: list[date] = []
    for day in trading_days:
        idx = np.searchsorted(dates, day, side="right") - 1
        if idx < 0 or dates[idx] != day:
            continue
        end = idx + 1
        # 条件 0: 价格波动幅度
        win_close = close_vals[max(0, end - max_window):end]
        c_high, c_low = win_close.max(), win_close.min()
        if c_low <= 0 or (c_high / c_low - 1) > price_range_pct:
            continue
        # 条件 1: BBI 上升趋势
        if not _check_bbi_uptrend_prefix_sum(
            bbi=bbi, cumsum_neg=cumsum_neg, cumsum_valid=cumsum_valid,
            first_valid_bbi=first_valid_bbi, end=end, tail_len=tail_len,
            min_w=bbi_min_window, max_w=max_window, q_thr=bbi_q_threshold,
        ):
            continue
        # 条件 2: KDJ 超卖
        j_today = j_vals[idx]
        j_window_clean = j_vals[max(0, end - max_window):end]
        j_window_clean = j_window_clean[~np.isnan(j_window_clean)]
        if len(j_window_clean) == 0:
            continue
        j_quantile = float(np.quantile(j_window_clean, j_q_threshold))
        if not (j_today < j_threshold or j_today <= j_quantile):
            continue
        # 条件 3: DIF > 0
        if dif_vals[idx] <= 0:
            continue
        code_signals.append(day)
    return code_signals


def _check_bbi_uptrend_prefix_sum(
    *,
    bbi: np.ndarray,
    cumsum_neg: np.ndarray,
    cumsum_valid: np.ndarray,
    first_valid_bbi: int,
    end: int,
    tail_len: int,
    min_w: int,
    max_w: int,
    q_thr: float,
) -> bool:
    """前缀和加速的 BBI 上升趋势检查。"""
    window_start = max(0, end - tail_len)
    seg_first_valid = max(window_start, first_valid_bbi)
    n_valid = end - seg_first_valid
    if n_valid < min_w:
        return False

    longest = min(n_valid, max_w)
    for w in range(longest, min_w - 1, -1):
        seg_start = end - w
        if seg_start < seg_first_valid:
            continue
        if bbi[seg_start] <= 0:
            continue
        # diff 窗口: bbi_diff[seg_start:end-1]
        diff_len = int(cumsum_valid[end - 1] - cumsum_valid[seg_start])
        if diff_len == 0:
            continue
        neg_count = int(cumsum_neg[end - 1] - cumsum_neg[seg_start])
        # quantile 线性插值的分位位置
        j = int(q_thr * (diff_len - 1))
        if neg_count <= j:
            return True
        if neg_count > j + 1:
            continue
        # 边界: neg_count == j + 1，需精确插值
        diffs = np.diff(bbi[seg_start:end])
        diffs = diffs[~np.isnan(diffs)]
        if np.quantile(diffs, q_thr) >= 0:
            return True
    return False


def check_bbi_uptrend_fast(
    bbi_seg: np.ndarray, *, bbi_min_window: int, max_window: int,
    bbi_q_threshold: float,
) -> bool:
    """快速版 BBI 上升趋势检查，直接操作 numpy 数组。"""
    valid = bbi_seg[~np.isnan(bbi_seg)]
    if len(valid) < bbi_min_window:
        return False
    for w in range(min(len(valid), max_window), bbi_min_window - 1, -1):
        seg = valid[-w:]
        if seg[0] <= 0:
            continue
        if np.quantile(np.diff(seg), bbi_q_threshold) >= 0:
            return True
    return False
