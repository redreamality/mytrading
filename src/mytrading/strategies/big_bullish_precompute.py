from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd


def precompute_big_bullish_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    up_pct_threshold: float,
    upper_wick_pct_max: float,
    vol_lookback_n: int,
    vol_multiple: float,
    min_history: int,
    require_bullish_close: bool,
    ignore_zero_volume: bool,
    close_lt_zxdq_mult: float,
) -> dict[str, list[date]]:
    if not trading_days:
        return {}

    signals: dict[str, list[date]] = {}
    for code, df in data.items():
        per_stock = _compute_single_stock(
            df,
            trading_days,
            up_pct_threshold=up_pct_threshold,
            upper_wick_pct_max=upper_wick_pct_max,
            vol_lookback_n=vol_lookback_n,
            vol_multiple=vol_multiple,
            min_history=min_history,
            require_bullish_close=require_bullish_close,
            ignore_zero_volume=ignore_zero_volume,
            close_lt_zxdq_mult=close_lt_zxdq_mult,
        )
        if per_stock:
            signals[code] = per_stock
    return signals


def _compute_single_stock(
    df: pd.DataFrame,
    trading_days: list[date],
    *,
    up_pct_threshold: float,
    upper_wick_pct_max: float,
    vol_lookback_n: int,
    vol_multiple: float,
    min_history: int,
    require_bullish_close: bool,
    ignore_zero_volume: bool,
    close_lt_zxdq_mult: float,
) -> list[date]:
    if df.empty:
        return []

    dates = pd.to_datetime(df["date"]).dt.date.to_numpy()
    open_vals = df["open"].to_numpy(dtype=float)
    high_vals = df["high"].to_numpy(dtype=float)
    low_vals = df["low"].to_numpy(dtype=float)
    close_vals = df["close"].to_numpy(dtype=float)
    volume_vals = df["volume"].to_numpy(dtype=float)
    need_len = max(min_history, vol_lookback_n + 2)

    out: list[date] = []
    for day in trading_days:
        idx = int(np.searchsorted(dates, day, side="right") - 1)
        if idx < 0 or dates[idx] != day:
            continue
        if _passes_at(
            idx,
            open_vals,
            high_vals,
            low_vals,
            close_vals,
            volume_vals,
            need_len=need_len,
            up_pct_threshold=up_pct_threshold,
            upper_wick_pct_max=upper_wick_pct_max,
            vol_lookback_n=vol_lookback_n,
            vol_multiple=vol_multiple,
            require_bullish_close=require_bullish_close,
            ignore_zero_volume=ignore_zero_volume,
            close_lt_zxdq_mult=close_lt_zxdq_mult,
        ):
            out.append(day)
    return out


def _passes_at(
    idx: int,
    open_vals: np.ndarray,
    high_vals: np.ndarray,
    low_vals: np.ndarray,
    close_vals: np.ndarray,
    volume_vals: np.ndarray,
    *,
    need_len: int,
    up_pct_threshold: float,
    upper_wick_pct_max: float,
    vol_lookback_n: int,
    vol_multiple: float,
    require_bullish_close: bool,
    ignore_zero_volume: bool,
    close_lt_zxdq_mult: float,
) -> bool:
    if idx + 1 < need_len:
        return False
    open_price = open_vals[idx]
    high_price = high_vals[idx]
    low_price = low_vals[idx]
    close_price = close_vals[idx]
    prev_close = close_vals[idx - 1]
    if _invalid_bar(open_price, high_price, low_price, close_price, prev_close):
        return False
    if require_bullish_close and close_price < open_price:
        return False

    pct_change = close_price / prev_close - 1.0
    body_top = max(open_price, close_price)
    upper_wick_pct = (high_price - body_top) / body_top
    if pct_change <= up_pct_threshold or upper_wick_pct >= upper_wick_pct_max:
        return False

    volume_ratio = _volume_ratio(idx, volume_vals, vol_lookback_n, ignore_zero_volume)
    if not (np.isfinite(volume_ratio) and volume_ratio >= vol_multiple):
        return False

    start = idx + 1 - need_len
    white_line = _tail_white_line(close_vals[start:idx + 1])
    return np.isfinite(white_line) and close_price < white_line * close_lt_zxdq_mult


def _invalid_bar(
    open_price: float,
    high_price: float,
    low_price: float,
    close_price: float,
    prev_close: float,
) -> bool:
    return (
        prev_close <= 0
        or close_price <= 0
        or high_price < max(open_price, close_price)
        or low_price > min(open_price, close_price)
    )


def _volume_ratio(
    idx: int,
    volume_vals: np.ndarray,
    vol_lookback_n: int,
    ignore_zero_volume: bool,
) -> float:
    volume_hist = volume_vals[idx - vol_lookback_n:idx]
    if ignore_zero_volume:
        volume_hist = volume_hist[volume_hist != 0]
    if len(volume_hist) < max(3, int(vol_lookback_n * 0.6)):
        return np.nan
    avg_volume = float(volume_hist.mean())
    return float(volume_vals[idx] / avg_volume) if avg_volume > 0 else np.nan


def _tail_white_line(close_tail: np.ndarray) -> float:
    close = pd.Series(close_tail, dtype=float)
    white = close.ewm(span=10, adjust=False).mean().ewm(span=10, adjust=False).mean()
    return float(white.iloc[-1])
