from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.factors import KeyKBreakoutParams
from mytrading.factors.b2_confirmation import build_b2_confirmation_snapshot
from mytrading.indicators.zx_lines import compute_zx_lines


def precompute_key_k_breakout_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    params: KeyKBreakoutParams,
    require_red_layer_uptrend: bool,
) -> dict[str, list[date]]:
    trading_day_set = set(trading_days)
    signals: dict[str, list[date]] = {}
    for code, df in data.items():
        dates = _compute_single_stock(df, trading_day_set, params, require_red_layer_uptrend)
        if dates:
            signals[code] = dates
    return signals


def precompute_b2_key_k_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    params: KeyKBreakoutParams,
    require_red_layer_uptrend: bool,
) -> dict[str, list[date]]:
    key_k_signals = precompute_key_k_breakout_signals(
        data,
        trading_days,
        params=params,
        require_red_layer_uptrend=require_red_layer_uptrend,
    )
    out: dict[str, list[date]] = {}
    for code, dates in key_k_signals.items():
        df = data.get(code)
        if df is None or df.empty:
            continue
        filtered = [day for day in dates if _passes_b2_on_day(df, day)]
        if filtered:
            out[code] = filtered
    return out


def _passes_b2_on_day(df: pd.DataFrame, day: date) -> bool:
    dates = pd.to_datetime(df["date"], errors="coerce").dt.date
    hist = df[dates <= day]
    if hist.empty:
        return False
    return build_b2_confirmation_snapshot(hist).passed


def _compute_single_stock(
    df: pd.DataFrame,
    trading_days: set[date],
    params: KeyKBreakoutParams,
    require_red_layer_uptrend: bool,
) -> list[date]:
    if df.empty or len(df) < params.lookback + 2:
        return []

    ordered = df.sort_values("date").reset_index(drop=True)
    dates = _date_values(ordered)
    mask = _key_k_mask(ordered, params)
    if require_red_layer_uptrend:
        mask &= _red_layer_mask(ordered)
    return [day for day, passed in zip(dates, mask) if passed and day in trading_days]


def _date_values(df: pd.DataFrame) -> np.ndarray:
    return pd.to_datetime(df["date"]).dt.date.to_numpy()


def _key_k_mask(df: pd.DataFrame, params: KeyKBreakoutParams) -> np.ndarray:
    prev_close = df["close"].shift(1).astype(float)
    close_vals = df["close"].astype(float)
    open_vals = df["open"].astype(float)
    high_vals = df["high"].astype(float)
    low_vals = df["low"].astype(float)
    volume_vals = df["volume"].astype(float)
    prior_high = high_vals.shift(1).rolling(params.lookback).max()
    prior_low = low_vals.shift(1).rolling(params.lookback).min()
    avg_volume = volume_vals.shift(1).rolling(params.lookback).mean()

    body_top = pd.concat([open_vals, close_vals], axis=1).max(axis=1)
    upper_wick = (high_vals - body_top) / body_top.replace(0, np.nan)
    pct_change = close_vals / prev_close - 1.0
    volume_ratio = volume_vals / avg_volume
    breakout_margin = close_vals / prior_high - 1.0
    prior_range = prior_high / prior_low - 1.0

    return (
        (close_vals > open_vals)
        & (pct_change >= params.min_pct_change)
        & (volume_ratio >= params.min_volume_ratio)
        & (upper_wick <= params.max_upper_wick_pct)
        & (breakout_margin >= params.min_breakout_margin_pct)
        & (prior_range <= params.max_prior_range_pct)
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
