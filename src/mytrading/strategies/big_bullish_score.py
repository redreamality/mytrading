from __future__ import annotations

import numpy as np
import pandas as pd


def score_big_bullish_signal(hist: pd.DataFrame) -> float:
    if hist is None or len(hist) < 30:
        return 0.0
    tail = hist.sort_values("date").tail(140)
    arrays = (
        tail["open"].to_numpy(dtype=float),
        tail["high"].to_numpy(dtype=float),
        tail["low"].to_numpy(dtype=float),
        tail["close"].to_numpy(dtype=float),
        tail["volume"].to_numpy(dtype=float),
    )
    return _base_strength(arrays) + _bottom_retest_bonus(arrays)


def _base_strength(arrays: tuple[np.ndarray, ...]) -> float:
    open_vals, high_vals, _, close_vals, volume_vals = arrays
    idx = len(close_vals) - 1
    pct, volume_ratio = _bar_stats(idx, close_vals, volume_vals, 20)
    body_top = max(open_vals[idx], close_vals[idx])
    upper_wick = (high_vals[idx] - body_top) / body_top if body_top > 0 else 1.0
    return pct * 100.0 + min(volume_ratio, 5.0) * 2.0 - upper_wick * 20.0


def _bottom_retest_bonus(arrays: tuple[np.ndarray, ...]) -> float:
    open_vals, high_vals, low_vals, close_vals, volume_vals = arrays
    today_idx = len(close_vals) - 1
    best = 0.0
    for anchor_idx in range(today_idx - 3, max(0, today_idx - 30) - 1, -1):
        if not _anchor_ok(anchor_idx, arrays):
            continue
        middle_vol = volume_vals[anchor_idx + 1:today_idx]
        if len(middle_vol) == 0:
            continue
        shrink = float(np.nanmax(middle_vol) / volume_vals[anchor_idx])
        low_hold = float(np.nanmin(low_vals[anchor_idx + 1:today_idx]) / low_vals[anchor_idx])
        if shrink > 0.90 or low_hold < 0.98:
            continue
        if not _without_distribution(anchor_idx, today_idx, close_vals, volume_vals):
            continue
        pct, volume_ratio = _bar_stats(anchor_idx, close_vals, volume_vals, 20)
        quality = 50.0 + pct * 200.0 + min(volume_ratio, 5.0) * 4.0
        quality += max(0.0, 1.0 - shrink) * 20.0 + max(0.0, low_hold - 1.0) * 20.0
        best = max(best, quality)
    return best


def _anchor_ok(anchor_idx: int, arrays: tuple[np.ndarray, ...]) -> bool:
    open_vals, high_vals, _, close_vals, volume_vals = arrays
    pct, volume_ratio = _bar_stats(anchor_idx, close_vals, volume_vals, 20)
    return (
        close_vals[anchor_idx] > open_vals[anchor_idx]
        and np.isfinite(pct)
        and pct >= 0.05
        and np.isfinite(volume_ratio)
        and volume_ratio >= 2.0
        and _bottom_position_ok(anchor_idx, close_vals)
        and high_vals[anchor_idx] >= max(open_vals[anchor_idx], close_vals[anchor_idx])
    )


def _bottom_position_ok(anchor_idx: int, close_vals: np.ndarray) -> bool:
    window = close_vals[max(0, anchor_idx - 120):anchor_idx + 1]
    if len(window) < 40:
        return False
    low = float(np.nanmin(window))
    high = float(np.nanmax(window))
    if not np.isfinite(low) or not np.isfinite(high) or high <= low:
        return True
    return (close_vals[anchor_idx] - low) / (high - low) <= 0.70


def _without_distribution(
    anchor_idx: int,
    today_idx: int,
    close_vals: np.ndarray,
    volume_vals: np.ndarray,
) -> bool:
    anchor_volume = volume_vals[anchor_idx]
    for idx in range(anchor_idx + 1, today_idx):
        pct, _ = _bar_stats(idx, close_vals, volume_vals, 20)
        if volume_vals[idx] >= anchor_volume * 1.2 and np.isfinite(pct) and pct <= -0.03:
            return False
    return True


def _bar_stats(
    idx: int,
    close_vals: np.ndarray,
    volume_vals: np.ndarray,
    volume_lookback: int,
) -> tuple[float, float]:
    if idx < 1:
        return float("nan"), float("nan")
    prev_close = close_vals[idx - 1]
    pct_change = close_vals[idx] / prev_close - 1.0 if prev_close > 0 else float("nan")
    avg_volume = volume_vals[max(0, idx - volume_lookback):idx].mean()
    volume_ratio = volume_vals[idx] / avg_volume if avg_volume > 0 else float("nan")
    return float(pct_change), float(volume_ratio)
