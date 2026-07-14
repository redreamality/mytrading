from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class FirstYellowPullbackScanResult:
    hit_positions: tuple[int, ...]
    current_position: int | None
    current_passed: bool
    current_anchor: int | None
    current_touch: int | None
    white_above_days: int
    reclaim_days: int | None
    white_line: float
    yellow_line: float
    touch_breach_pct: float
    yellow_slope_pct: float
    low_to_yellow_pct: float
    close_to_yellow_pct: float


def build_first_yellow_pullback_scan_result(
    hits, pos, passed, anchor, touch, lows, closes, white, yellow, slope_days
) -> FirstYellowPullbackScanResult:
    valid_yellow = np.isfinite(yellow[pos]) and yellow[pos] != 0
    touch_breach = (
        lows[touch] / yellow[touch] - 1.0
        if touch is not None and np.isfinite(yellow[touch]) and yellow[touch] != 0
        else np.nan
    )
    prior = pos - slope_days
    slope = (
        yellow[pos] / yellow[prior] - 1.0
        if slope_days > 0 and prior >= 0 and np.isfinite(yellow[prior]) and yellow[prior] > 0
        else np.nan
    )
    return FirstYellowPullbackScanResult(
        hits,
        pos,
        passed,
        anchor,
        touch,
        0 if anchor is None else pos - anchor,
        None if touch is None else pos - touch,
        float(white[pos]),
        float(yellow[pos]),
        float(touch_breach),
        float(slope),
        float(lows[pos] / yellow[pos] - 1.0) if valid_yellow else np.nan,
        float(closes[pos] / yellow[pos] - 1.0) if valid_yellow else np.nan,
    )


def empty_first_yellow_pullback_scan_result() -> FirstYellowPullbackScanResult:
    return FirstYellowPullbackScanResult(
        (), None, False, None, None, 0, None, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan
    )
