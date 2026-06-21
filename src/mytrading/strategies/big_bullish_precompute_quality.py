from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators import compute_bbi, compute_kdj, compute_zx_lines


@dataclass(frozen=True)
class BigBullishQualityArrays:
    white: np.ndarray
    yellow: np.ndarray
    j: np.ndarray
    prev_j_min: np.ndarray
    price_position: np.ndarray


def build_quality_arrays(
    df: pd.DataFrame,
    *,
    line_source: str,
    prev_j_lookback: int,
    price_position_lookback: int,
) -> BigBullishQualityArrays:
    zxdq, yellow = compute_zx_lines(df)
    white = compute_bbi(df) if line_source == "bbi" else zxdq
    j = compute_kdj(df)["J"]
    prev_j_min = j.shift(1).rolling(max(1, prev_j_lookback), min_periods=1).min()
    price_position = _rolling_price_position(df, price_position_lookback)
    return BigBullishQualityArrays(
        white=white.to_numpy(dtype=float),
        yellow=yellow.to_numpy(dtype=float),
        j=j.to_numpy(dtype=float),
        prev_j_min=prev_j_min.to_numpy(dtype=float),
        price_position=price_position.to_numpy(dtype=float),
    )


def quality_passes(
    idx: int,
    close_price: float,
    volume_ratio: float,
    arrays: BigBullishQualityArrays,
    *,
    close_lt_line_mult: float,
    vol_multiple_max: float | None,
    max_kdj_j: float | None,
    prev_j_max: float | None,
    require_j_turn_up: bool,
    require_zhixing_right_side: bool,
    max_price_position: float | None,
) -> bool:
    white = arrays.white[idx]
    yellow = arrays.yellow[idx]
    if not (np.isfinite(white) and white > 0 and close_price < white * close_lt_line_mult):
        return False
    if vol_multiple_max is not None and volume_ratio > vol_multiple_max:
        return False
    if max_kdj_j is not None and not _below(arrays.j[idx], max_kdj_j):
        return False
    if prev_j_max is not None and not _below_or_equal(arrays.prev_j_min[idx], prev_j_max):
        return False
    if require_j_turn_up and not _turns_up(arrays.j, idx):
        return False
    if require_zhixing_right_side and not _right_side(close_price, white, yellow):
        return False
    if max_price_position is not None and not _below_or_equal(arrays.price_position[idx], max_price_position):
        return False
    return True


def _rolling_price_position(df: pd.DataFrame, lookback: int) -> pd.Series:
    min_periods = max(40, int(lookback * 0.6))
    low = df["low"].rolling(lookback, min_periods=min_periods).min()
    high = df["high"].rolling(lookback, min_periods=min_periods).max()
    spread = high - low
    return (df["close"] - low) / spread.where(spread > 0)


def _below(value: float, limit: float) -> bool:
    return bool(np.isfinite(value) and value < limit)


def _below_or_equal(value: float, limit: float) -> bool:
    return bool(np.isfinite(value) and value <= limit)


def _turns_up(j: np.ndarray, idx: int) -> bool:
    return bool(idx > 0 and np.isfinite(j[idx]) and np.isfinite(j[idx - 1]) and j[idx] > j[idx - 1])


def _right_side(close_price: float, white: float, yellow: float) -> bool:
    return bool(np.isfinite(white) and np.isfinite(yellow) and white > yellow and close_price > yellow)
