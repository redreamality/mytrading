from __future__ import annotations

import numpy as np
import pandas as pd

from mytrading.factors.first_yellow_pullback_scan_result import (
    FirstYellowPullbackScanResult,
    build_first_yellow_pullback_scan_result,
    empty_first_yellow_pullback_scan_result,
)
from mytrading.factors.zhixing_lines import get_zhixing_line_series


def scan_first_yellow_pullback_positions(
    hist: pd.DataFrame,
    *,
    lookback_days: int = 120,
    min_white_above_days: int = 20,
    max_reclaim_days: int | None = None,
    max_touch_breach_pct: float | None = None,
    yellow_slope_days: int = 0,
    min_yellow_slope_pct: float = -1.0,
) -> list[int]:
    return list(
        analyze_first_yellow_pullback(
            hist,
            lookback_days=lookback_days,
            min_white_above_days=min_white_above_days,
            max_reclaim_days=max_reclaim_days,
            max_touch_breach_pct=max_touch_breach_pct,
            yellow_slope_days=yellow_slope_days,
            min_yellow_slope_pct=min_yellow_slope_pct,
        ).hit_positions
    )


def analyze_first_yellow_pullback(
    hist: pd.DataFrame,
    *,
    lookback_days: int = 120,
    min_white_above_days: int = 20,
    max_reclaim_days: int | None = None,
    max_touch_breach_pct: float | None = None,
    yellow_slope_days: int = 0,
    min_yellow_slope_pct: float = -1.0,
) -> FirstYellowPullbackScanResult:
    if hist.empty:
        return empty_first_yellow_pullback_scan_result()
    ordered = hist.sort_values("date").reset_index(drop=True)
    white, yellow = get_zhixing_line_series(ordered)
    return _scan_positions(
        ordered["low"].to_numpy(dtype=float),
        ordered["close"].to_numpy(dtype=float),
        white.to_numpy(dtype=float),
        yellow.to_numpy(dtype=float),
        lookback_days=lookback_days,
        min_white_above_days=min_white_above_days,
        max_reclaim_days=max_reclaim_days,
        max_touch_breach_pct=max_touch_breach_pct,
        yellow_slope_days=yellow_slope_days,
        min_yellow_slope_pct=min_yellow_slope_pct,
    )


def _scan_positions(
    lows: np.ndarray,
    closes: np.ndarray,
    white: np.ndarray,
    yellow: np.ndarray,
    *,
    lookback_days: int,
    min_white_above_days: int,
    max_reclaim_days: int | None,
    max_touch_breach_pct: float | None,
    yellow_slope_days: int,
    min_yellow_slope_pct: float,
) -> FirstYellowPullbackScanResult:
    anchor: int | None = None
    touch: int | None = None
    reclaimed = False
    hits: list[int] = []
    current_passed = False
    for pos in range(len(closes)):
        current_passed = False
        if not all(np.isfinite(value) for value in (lows[pos], closes[pos], white[pos], yellow[pos])):
            anchor, touch, reclaimed = None, None, False
            continue
        if white[pos] <= yellow[pos]:
            anchor, touch, reclaimed = pos, None, False
            continue
        if anchor is None or pos - anchor >= lookback_days:
            anchor, touch, reclaimed = None, None, False
            continue
        if touch is None and lows[pos] <= yellow[pos]:
            touch = pos
        if touch is None or reclaimed or closes[pos] < yellow[pos]:
            continue
        reclaimed = True
        if pos - anchor < min_white_above_days:
            continue
        if first_yellow_pullback_quality_ok(
            pos,
            touch,
            lows,
            yellow,
            max_reclaim_days=max_reclaim_days,
            max_touch_breach_pct=max_touch_breach_pct,
            yellow_slope_days=yellow_slope_days,
            min_yellow_slope_pct=min_yellow_slope_pct,
        ):
            hits.append(pos)
            current_passed = True
    return build_first_yellow_pullback_scan_result(
        tuple(hits),
        len(closes) - 1,
        current_passed,
        anchor,
        touch,
        lows,
        closes,
        white,
        yellow,
        yellow_slope_days,
    )


def first_yellow_pullback_quality_ok(
    pos: int,
    touch: int,
    lows: np.ndarray,
    yellow: np.ndarray,
    *,
    max_reclaim_days: int | None,
    max_touch_breach_pct: float | None,
    yellow_slope_days: int,
    min_yellow_slope_pct: float,
) -> bool:
    if max_reclaim_days is not None and pos - touch > max_reclaim_days:
        return False
    breach = lows[touch] / yellow[touch] - 1.0
    if max_touch_breach_pct is not None and breach < -max_touch_breach_pct:
        return False
    if yellow_slope_days <= 0:
        return True
    prior = pos - yellow_slope_days
    if prior < 0 or not np.isfinite(yellow[prior]) or yellow[prior] <= 0:
        return False
    slope = yellow[pos] / yellow[prior] - 1.0
    return bool(slope >= min_yellow_slope_pct)
