from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators import compute_bbi, compute_kdj, compute_zx_lines


@dataclass(frozen=True)
class BullishBreakoutQualitySnapshot:
    passed: bool
    line_source: str
    white_line: float
    yellow_line: float
    close_to_white: float
    kdj_j: float
    prev_j_min: float
    j_turn_up: bool
    right_side: bool
    price_position: float
    line_nearby: bool
    volume_not_extreme: bool
    j_ok: bool
    b1_precondition: bool
    low_or_mid: bool


def build_bullish_breakout_quality_snapshot(
    ordered: pd.DataFrame,
    *,
    line_source: str,
    close_lt_line_mult: float,
    volume_ratio: float,
    vol_multiple_max: float | None,
    max_kdj_j: float | None,
    prev_j_max: float | None,
    prev_j_lookback: int,
    require_j_turn_up: bool,
    require_zhixing_right_side: bool,
    price_position_lookback: int,
    max_price_position: float | None,
) -> BullishBreakoutQualitySnapshot:
    close_price = float(ordered["close"].iloc[-1])
    white, yellow = _line_values(ordered, line_source)
    kdj_j, prev_j_min, j_turn_up = _kdj_context(ordered, prev_j_lookback)
    price_position = _price_position(ordered, price_position_lookback)

    close_to_white = close_price / white if np.isfinite(white) and white > 0 else float("nan")
    line_nearby = np.isfinite(close_to_white) and close_to_white < close_lt_line_mult
    volume_not_extreme = vol_multiple_max is None or volume_ratio <= vol_multiple_max
    j_ok = max_kdj_j is None or (np.isfinite(kdj_j) and kdj_j < max_kdj_j)
    b1_precondition = prev_j_max is None or (np.isfinite(prev_j_min) and prev_j_min <= prev_j_max)
    low_or_mid = max_price_position is None or (
        np.isfinite(price_position) and price_position <= max_price_position
    )
    right_side = _right_side(close_price, white, yellow)
    passed = (
        line_nearby
        and volume_not_extreme
        and j_ok
        and b1_precondition
        and low_or_mid
        and (not require_j_turn_up or j_turn_up)
        and (not require_zhixing_right_side or right_side)
    )
    return BullishBreakoutQualitySnapshot(
        passed=bool(passed),
        line_source=line_source,
        white_line=white,
        yellow_line=yellow,
        close_to_white=close_to_white,
        kdj_j=kdj_j,
        prev_j_min=prev_j_min,
        j_turn_up=bool(j_turn_up),
        right_side=bool(right_side),
        price_position=price_position,
        line_nearby=bool(line_nearby),
        volume_not_extreme=bool(volume_not_extreme),
        j_ok=bool(j_ok),
        b1_precondition=bool(b1_precondition),
        low_or_mid=bool(low_or_mid),
    )


def _line_values(ordered: pd.DataFrame, line_source: str) -> tuple[float, float]:
    zxdq, yellow = compute_zx_lines(ordered)
    if line_source == "bbi":
        white = compute_bbi(ordered)
    else:
        white = zxdq
    return _last_float(white), _last_float(yellow)


def _kdj_context(ordered: pd.DataFrame, prev_j_lookback: int) -> tuple[float, float, bool]:
    kdj = compute_kdj(ordered)
    j_series = kdj["J"]
    j_value = _last_float(j_series)
    prev_j = float(j_series.iloc[-2]) if len(j_series) >= 2 and pd.notna(j_series.iloc[-2]) else float("nan")
    start = max(0, len(j_series) - 1 - max(1, prev_j_lookback))
    prev_window = j_series.iloc[start:-1].dropna()
    prev_j_min = float(prev_window.min()) if not prev_window.empty else float("nan")
    return j_value, prev_j_min, bool(np.isfinite(j_value) and np.isfinite(prev_j) and j_value > prev_j)


def _price_position(ordered: pd.DataFrame, lookback: int) -> float:
    if lookback <= 1:
        return float("nan")
    window = ordered.tail(lookback)
    if len(window) < max(40, int(lookback * 0.6)):
        return float("nan")
    low = float(window["low"].min())
    high = float(window["high"].max())
    close = float(window["close"].iloc[-1])
    return float((close - low) / (high - low)) if np.isfinite(low) and high > low else float("nan")


def _right_side(close_price: float, white: float, yellow: float) -> bool:
    return np.isfinite(white) and np.isfinite(yellow) and white > yellow and close_price > yellow


def _last_float(series: pd.Series) -> float:
    value = series.iloc[-1] if not series.empty else float("nan")
    return float(value) if pd.notna(value) else float("nan")
