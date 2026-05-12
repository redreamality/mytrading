from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.indicators import compute_kdj
from mytrading.indicators.zx_lines import compute_zx_lines


def precompute_b2_confirmation_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    require_red_layer_uptrend: bool,
) -> dict[str, list[date]]:
    trading_day_set = set(trading_days)
    signals: dict[str, list[date]] = {}
    for code, df in data.items():
        dates = _compute_single_stock(df, trading_day_set, require_red_layer_uptrend)
        if dates:
            signals[code] = dates
    return signals


def _compute_single_stock(
    df: pd.DataFrame,
    trading_days: set[date],
    require_red_layer_uptrend: bool,
) -> list[date]:
    if df.empty or len(df) < 2:
        return []
    ordered = df.sort_values("date").reset_index(drop=True)
    dates = pd.to_datetime(ordered["date"]).dt.date.to_numpy()
    mask = _b2_mask(ordered)
    if require_red_layer_uptrend:
        mask &= _red_layer_mask(ordered)
    return [day for day, passed in zip(dates, mask) if passed and day in trading_days]


def _b2_mask(df: pd.DataFrame) -> np.ndarray:
    close_vals = df["close"].astype(float)
    open_vals = df["open"].astype(float)
    high_vals = df["high"].astype(float)
    prev_close = close_vals.shift(1)
    pct_change = close_vals / prev_close - 1.0
    volume_ratio = df["volume"].astype(float) / df["volume"].astype(float).shift(1)
    body_top = pd.concat([open_vals, close_vals], axis=1).max(axis=1)
    upper_wick = (high_vals - body_top) / body_top.replace(0, np.nan)
    j_vals = compute_kdj(df)["J"].astype(float)
    return (
        (close_vals >= open_vals)
        & (pct_change >= 0.04)
        & (j_vals < 55.0)
        & (volume_ratio >= 1.0)
        & (upper_wick <= 0.02)
    ).to_numpy(dtype=bool)


def _red_layer_mask(df: pd.DataFrame) -> np.ndarray:
    close_vals = df["close"].to_numpy(dtype=float)
    white, yellow = compute_zx_lines(df)
    white_vals = white.to_numpy(dtype=float)
    yellow_vals = yellow.to_numpy(dtype=float)
    return (
        np.isfinite(white_vals)
        & np.isfinite(yellow_vals)
        & (white_vals > yellow_vals)
        & (close_vals > yellow_vals)
    )
