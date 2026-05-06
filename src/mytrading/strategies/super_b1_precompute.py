# ABOUTME: SuperB1 策略信号预计算。复用 BBI-KDJ 前缀和加速结果，
# 叠加盘整/跌幅/J 极低/知行约束。每只股票仅扫一次指标。
"""SuperB1 预计算信号"""
from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from mytrading.indicators import compute_kdj
from mytrading.indicators.zx_lines import compute_zx_lines
from mytrading.strategies.bbi_kdj_precompute import precompute_bbi_kdj_signals
from mytrading.strategies.super_b1_filters import (
    check_j_extreme,
    check_today_constraints,
    check_today_drop,
    check_zx_at,
    find_tm_pos,
)


def precompute_super_b1_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    lookback_n: int,
    close_vol_pct: float,
    price_drop_pct: float,
    j_threshold: float,
    j_q_threshold: float,
    bbi_params: dict[str, Any],
    extra_for_bbi: int,
) -> dict[str, list[date]]:
    """一次性预计算所有股票的 SuperB1 信号日期列表。"""
    if not trading_days:
        return {}

    candidate_days = _build_candidate_trading_days(
        data, min(trading_days), max(trading_days), lookback_n
    )
    bbi_signals = precompute_bbi_kdj_signals(data, candidate_days, **bbi_params)

    min_len = lookback_n + extra_for_bbi
    signals: dict[str, list[date]] = {}
    for code, df in data.items():
        bbi_dates = bbi_signals.get(code)
        if not bbi_dates:
            continue
        per_stock = _evaluate_per_stock(
            df, trading_days, set(bbi_dates),
            lookback_n=lookback_n,
            close_vol_pct=close_vol_pct,
            price_drop_pct=price_drop_pct,
            j_threshold=j_threshold,
            j_q_threshold=j_q_threshold,
            min_len=min_len,
        )
        if per_stock:
            signals[code] = per_stock
    return signals


def _evaluate_per_stock(
    df: pd.DataFrame,
    trading_days: list[date],
    bbi_dates_set: set[date],
    *,
    lookback_n: int,
    close_vol_pct: float,
    price_drop_pct: float,
    j_threshold: float,
    j_q_threshold: float,
    min_len: int,
) -> list[date]:
    if df.empty:
        return []
    dates_arr = (
        df["date"].values
        if df["date"].dtype == "object"
        else pd.to_datetime(df["date"]).dt.date.values
    )
    close = df["close"].values.astype(float)
    high = df["high"].values.astype(float)
    low = df["low"].values.astype(float)
    j_vals = compute_kdj(df)["J"].values
    zxdq, zxdkx = compute_zx_lines(df)
    zxdq_vals = zxdq.values
    zxdkx_vals = zxdkx.values

    out: list[date] = []
    for day in trading_days:
        idx = int(np.searchsorted(dates_arr, day, side="right") - 1)
        if idx < 0 or dates_arr[idx] != day:
            continue
        # 与原 _passes_filters 中 `if len(hist) < lookback_n + _extra_for_bbi: return False` 等价
        if idx + 1 < min_len:
            continue
        if not check_today_constraints(close, high, low, idx):
            continue
        tm_pos = find_tm_pos(
            dates_arr, idx, lookback_n, bbi_dates_set, close, close_vol_pct,
        )
        if tm_pos is None:
            continue
        if not check_zx_at(
            zxdq_vals, zxdkx_vals, close, tm_pos,
            require_close_gt_long=True, require_short_gt_long=True,
        ):
            continue
        if not check_today_drop(close, idx, price_drop_pct):
            continue
        if not check_j_extreme(j_vals, idx, lookback_n, j_threshold, j_q_threshold):
            continue
        if not check_zx_at(
            zxdq_vals, zxdkx_vals, close, idx,
            require_close_gt_long=False, require_short_gt_long=True,
        ):
            continue
        out.append(day)
    return out


def _build_candidate_trading_days(
    data: dict[str, pd.DataFrame],
    earliest_target: date,
    latest_target: date,
    lookback_n: int,
) -> list[date]:
    """t_m 可能落在 trading_day 之前 lookback_n 天，扩出实际交易日列表用于 BBI 预计算。"""
    all_dates: set[date] = set()
    for df in data.values():
        if df.empty:
            continue
        col = df["date"]
        if col.dtype == "object":
            all_dates.update(col.values)
        else:
            all_dates.update(pd.to_datetime(col).dt.date.values)
    if not all_dates:
        return []
    sorted_dates = sorted(all_dates)
    cutoff_lower = sorted_dates[0]
    for i, d in enumerate(sorted_dates):
        if d >= earliest_target:
            cutoff_lower = sorted_dates[max(0, i - lookback_n)]
            break
    return [d for d in sorted_dates if cutoff_lower <= d <= latest_target]
