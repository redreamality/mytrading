from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.factors.zhixing_lines import get_zhixing_line_series


@dataclass(frozen=True)
class FirstYellowPullbackSnapshot:
    passed: bool
    weak_anchor_offset: int | None
    white_above_days: int
    touch_start_offset: int | None
    reclaim_days: int | None
    white_line: float
    yellow_line: float
    low_to_yellow_pct: float
    close_to_yellow_pct: float


def build_first_yellow_pullback_snapshot(
    hist: pd.DataFrame,
    *,
    lookback_days: int = 120,
    min_white_above_days: int = 20,
) -> FirstYellowPullbackSnapshot:
    if hist.empty:
        return _empty_snapshot()
    ordered = hist.sort_values("date").reset_index(drop=True)
    white, yellow = get_zhixing_line_series(ordered)
    return _evaluate_at(
        len(ordered) - 1,
        ordered["low"].to_numpy(dtype=float),
        ordered["close"].to_numpy(dtype=float),
        white.to_numpy(dtype=float),
        yellow.to_numpy(dtype=float),
        lookback_days=lookback_days,
        min_white_above_days=min_white_above_days,
    )


def scan_first_yellow_pullback_positions(
    hist: pd.DataFrame,
    *,
    lookback_days: int = 120,
    min_white_above_days: int = 20,
) -> list[int]:
    if hist.empty:
        return []
    ordered = hist.sort_values("date").reset_index(drop=True)
    white, yellow = get_zhixing_line_series(ordered)
    return _scan_positions(
        ordered["low"].to_numpy(dtype=float),
        ordered["close"].to_numpy(dtype=float),
        white.to_numpy(dtype=float),
        yellow.to_numpy(dtype=float),
        lookback_days=lookback_days,
        min_white_above_days=min_white_above_days,
    )


def _scan_positions(
    lows: np.ndarray,
    closes: np.ndarray,
    white: np.ndarray,
    yellow: np.ndarray,
    *,
    lookback_days: int,
    min_white_above_days: int,
) -> list[int]:
    anchor: int | None = None
    touch: int | None = None
    reclaimed = False
    hits: list[int] = []
    for pos in range(len(closes)):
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
        if pos - anchor >= min_white_above_days:
            hits.append(pos)
    return hits


def _evaluate_at(
    pos: int,
    lows: np.ndarray,
    closes: np.ndarray,
    white: np.ndarray,
    yellow: np.ndarray,
    *,
    lookback_days: int,
    min_white_above_days: int,
) -> FirstYellowPullbackSnapshot:
    current_values = (lows[pos], closes[pos], white[pos], yellow[pos])
    if not all(np.isfinite(value) for value in current_values):
        return _empty_snapshot()
    start = max(0, pos - lookback_days + 1)
    prior = np.arange(start, pos)
    weak = prior[
        np.isfinite(white[prior])
        & np.isfinite(yellow[prior])
        & (white[prior] <= yellow[prior])
    ]
    if weak.size == 0:
        return _empty_snapshot(white[pos], yellow[pos], lows[pos], closes[pos])
    anchor = int(weak[-1])
    run = np.arange(anchor + 1, pos + 1)
    strong = (
        np.isfinite(white[run])
        & np.isfinite(yellow[run])
        & (white[run] > yellow[run])
    )
    if len(run) < min_white_above_days or not bool(strong.all()):
        return _snapshot(False, anchor, pos, None, lows, closes, white, yellow)
    touches = run[lows[run] <= yellow[run]]
    if touches.size == 0:
        return _snapshot(False, anchor, pos, None, lows, closes, white, yellow)
    touch = int(touches[0])
    reclaimed_earlier = np.any(closes[touch:pos] >= yellow[touch:pos])
    passed = bool(not reclaimed_earlier and closes[pos] >= yellow[pos])
    return _snapshot(passed, anchor, pos, touch, lows, closes, white, yellow)


def _snapshot(
    passed: bool,
    anchor: int,
    pos: int,
    touch: int | None,
    lows: np.ndarray,
    closes: np.ndarray,
    white: np.ndarray,
    yellow: np.ndarray,
) -> FirstYellowPullbackSnapshot:
    return FirstYellowPullbackSnapshot(
        passed=passed,
        weak_anchor_offset=anchor - pos,
        white_above_days=pos - anchor,
        touch_start_offset=None if touch is None else touch - pos,
        reclaim_days=None if touch is None else pos - touch,
        white_line=float(white[pos]),
        yellow_line=float(yellow[pos]),
        low_to_yellow_pct=float(lows[pos] / yellow[pos] - 1.0),
        close_to_yellow_pct=float(closes[pos] / yellow[pos] - 1.0),
    )


def _empty_snapshot(
    white: float = np.nan,
    yellow: float = np.nan,
    low: float = np.nan,
    close: float = np.nan,
) -> FirstYellowPullbackSnapshot:
    low_gap = low / yellow - 1.0 if np.isfinite(yellow) and yellow != 0 else np.nan
    close_gap = close / yellow - 1.0 if np.isfinite(yellow) and yellow != 0 else np.nan
    return FirstYellowPullbackSnapshot(False, None, 0, None, None, white, yellow, low_gap, close_gap)
