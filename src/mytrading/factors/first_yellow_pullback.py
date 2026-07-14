from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from mytrading.factors.first_yellow_pullback_scan import analyze_first_yellow_pullback


@dataclass(frozen=True)
class FirstYellowPullbackSnapshot:
    passed: bool
    weak_anchor_offset: int | None
    white_above_days: int
    touch_start_offset: int | None
    reclaim_days: int | None
    white_line: float
    yellow_line: float
    touch_breach_pct: float
    yellow_slope_pct: float
    low_to_yellow_pct: float
    close_to_yellow_pct: float


def build_first_yellow_pullback_snapshot(
    hist: pd.DataFrame,
    *,
    lookback_days: int = 120,
    min_white_above_days: int = 20,
    max_reclaim_days: int | None = None,
    max_touch_breach_pct: float | None = None,
    yellow_slope_days: int = 0,
    min_yellow_slope_pct: float = -1.0,
) -> FirstYellowPullbackSnapshot:
    result = analyze_first_yellow_pullback(
        hist,
        lookback_days=lookback_days,
        min_white_above_days=min_white_above_days,
        max_reclaim_days=max_reclaim_days,
        max_touch_breach_pct=max_touch_breach_pct,
        yellow_slope_days=yellow_slope_days,
        min_yellow_slope_pct=min_yellow_slope_pct,
    )
    return FirstYellowPullbackSnapshot(
        passed=result.current_passed,
        weak_anchor_offset=_offset(result.current_anchor, result.current_position),
        white_above_days=result.white_above_days,
        touch_start_offset=_offset(result.current_touch, result.current_position),
        reclaim_days=result.reclaim_days,
        white_line=result.white_line,
        yellow_line=result.yellow_line,
        touch_breach_pct=result.touch_breach_pct,
        yellow_slope_pct=result.yellow_slope_pct,
        low_to_yellow_pct=result.low_to_yellow_pct,
        close_to_yellow_pct=result.close_to_yellow_pct,
    )


def _offset(index: int | None, current: int | None) -> int | None:
    return None if index is None or current is None else index - current
