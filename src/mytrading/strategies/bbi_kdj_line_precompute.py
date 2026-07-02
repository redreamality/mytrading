from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.indicators import compute_bbi, compute_kdj
from mytrading.strategies.stable_lady_s1_guard import (
    recent_s1_flags,
    recent_s1_flags_before_index,
)
from mytrading.factors.zhixing_lines import get_zhixing_line_series


def precompute_bbi_kdj_line_lifecycle_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    j_threshold: float,
    bbi_near_pct: float = 0.03,
    bbi_flat_tolerance_pct: float = 0.003,
    s1_lookback_days: int = 0,
) -> dict[str, list[date]]:
    if not trading_days:
        return {}

    signals: dict[str, list[date]] = {}
    for code, df in data.items():
        code_signals = _compute_single_stock(
            df,
            trading_days,
            j_threshold=j_threshold,
            bbi_near_pct=bbi_near_pct,
            bbi_flat_tolerance_pct=bbi_flat_tolerance_pct,
            s1_lookback_days=s1_lookback_days,
        )
        if code_signals:
            signals[code] = code_signals
    return signals


def _compute_single_stock(
    df: pd.DataFrame,
    trading_days: list[date],
    *,
    j_threshold: float,
    bbi_near_pct: float,
    bbi_flat_tolerance_pct: float,
    s1_lookback_days: int,
) -> list[date]:
    if df.empty:
        return []
    dates = df["date"].values if df["date"].dtype == "object" else pd.to_datetime(df["date"]).dt.date.values
    bbi = compute_bbi(df).to_numpy(dtype=float)
    j_vals = compute_kdj(df)["J"].to_numpy(dtype=float)
    close_vals = df["close"].to_numpy(dtype=float)
    white, yellow = get_zhixing_line_series(df)
    white_vals = white.to_numpy(dtype=float)
    yellow_vals = yellow.to_numpy(dtype=float)
    s1_flags = recent_s1_flags(df) if s1_lookback_days > 0 else None
    day_set = set(trading_days)
    candidates = np.flatnonzero(_entry_mask(
        close_vals=close_vals,
        bbi=bbi,
        j_vals=j_vals,
        white_vals=white_vals,
        yellow_vals=yellow_vals,
        j_threshold=j_threshold,
        bbi_near_pct=bbi_near_pct,
        bbi_flat_tolerance_pct=bbi_flat_tolerance_pct,
    ))

    code_signals: list[date] = []
    for idx in candidates:
        day = dates[idx]
        if day not in day_set:
            continue
        if s1_flags is not None and recent_s1_flags_before_index(s1_flags, idx, s1_lookback_days):
            continue
        code_signals.append(day)
    return code_signals


def _entry_mask(
    *,
    close_vals: np.ndarray,
    bbi: np.ndarray,
    j_vals: np.ndarray,
    white_vals: np.ndarray,
    yellow_vals: np.ndarray,
    j_threshold: float,
    bbi_near_pct: float,
    bbi_flat_tolerance_pct: float,
) -> np.ndarray:
    finite = np.isfinite(close_vals) & np.isfinite(bbi) & (bbi > 0)
    flat_or_up = np.zeros(len(bbi), dtype=bool)
    if len(bbi) > 1:
        diff = bbi[1:] - bbi[:-1]
        flat_or_up[1:] = np.isfinite(diff) & (diff >= -np.abs(bbi[1:]) * bbi_flat_tolerance_pct)
    near_bbi = np.zeros(len(bbi), dtype=bool)
    near_bbi[finite] = np.abs(close_vals[finite] / bbi[finite] - 1.0) <= bbi_near_pct
    kdj_ok = np.isfinite(j_vals) & (j_vals <= j_threshold)
    line_ok = np.isfinite(white_vals) & np.isfinite(yellow_vals) & (white_vals > yellow_vals) & (close_vals > yellow_vals)
    return finite & flat_or_up & near_bbi & kdj_ok & line_ok
