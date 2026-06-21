from __future__ import annotations

import numpy as np

from mytrading.strategies.big_bullish_precompute_quality import (
    BigBullishQualityArrays,
    quality_passes,
)


def bar_passes(
    idx: int,
    arrays: tuple[np.ndarray, ...],
    quality_arrays: BigBullishQualityArrays,
    *,
    need_len: int,
    up_pct_threshold: float,
    upper_wick_pct_max: float,
    vol_lookback_n: int,
    vol_multiple: float,
    require_bullish_close: bool,
    ignore_zero_volume: bool,
    close_lt_zxdq_mult: float,
    vol_multiple_max: float | None,
    max_kdj_j: float | None,
    prev_j_max: float | None,
    require_j_turn_up: bool,
    require_zhixing_right_side: bool,
    max_price_position: float | None,
) -> bool:
    open_vals, high_vals, low_vals, close_vals, volume_vals = arrays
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

    return quality_passes(
        idx,
        close_price,
        volume_ratio,
        quality_arrays,
        close_lt_line_mult=close_lt_zxdq_mult,
        vol_multiple_max=vol_multiple_max,
        max_kdj_j=max_kdj_j,
        prev_j_max=prev_j_max,
        require_j_turn_up=require_j_turn_up,
        require_zhixing_right_side=require_zhixing_right_side,
        max_price_position=max_price_position,
    )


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
