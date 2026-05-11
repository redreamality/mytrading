from __future__ import annotations

import numpy as np

from mytrading.factors.brick_turn_types import (
    BrickTurnParams,
    BrickTurnSnapshot,
    failed_brick_turn_snapshot,
)


def build_brick_colors(open_vals: np.ndarray, close_vals: np.ndarray) -> np.ndarray:
    colors: list[str] = []
    previous = "red" if close_vals[0] >= open_vals[0] else "green"
    for idx, close_price in enumerate(close_vals):
        if idx == 0:
            colors.append(previous)
            continue
        prev_close = close_vals[idx - 1]
        if close_price > prev_close:
            previous = "red"
        elif close_price < prev_close:
            previous = "green"
        colors.append(previous)
    return np.array(colors, dtype=object)


def evaluate_brick_turn_at(
    idx: int,
    open_vals: np.ndarray,
    high_vals: np.ndarray,
    low_vals: np.ndarray,
    close_vals: np.ndarray,
    volume_vals: np.ndarray,
    colors: np.ndarray,
    white_vals: np.ndarray,
    yellow_vals: np.ndarray,
    *,
    params: BrickTurnParams,
) -> BrickTurnSnapshot:
    if idx < 2 or idx >= len(close_vals):
        return failed_brick_turn_snapshot()

    current_color = str(colors[idx])
    previous_color = str(colors[idx - 1])
    previous_green_count = _count_backward(colors, idx - 1, "green")
    consecutive_red = _count_backward(colors, idx, "red")
    body_ratio, lower_wick_ratio, pct_change = _bar_stats(
        idx, open_vals, high_vals, low_vals, close_vals,
    )
    volume_ratio = _volume_ratio(idx, volume_vals, params.volume_lookback)
    gap_open_pct = open_vals[idx] / close_vals[idx - 1] - 1.0 if close_vals[idx - 1] > 0 else np.nan
    yellow_distance_pct = _yellow_distance(idx, close_vals, yellow_vals)
    white_above_yellow = _white_above_yellow(idx, white_vals, yellow_vals)
    color_flip = previous_color == "green" and current_color == "red"
    strong_red = close_vals[idx] > open_vals[idx] and body_ratio >= params.strong_body_ratio
    hammer_like = lower_wick_ratio > params.max_lower_wick_ratio
    covers_previous_green = close_vals[idx] >= max(open_vals[idx - 1], close_vals[idx - 1])
    cycle_ready = previous_green_count >= params.turn_count
    passed = (
        color_flip
        and previous_green_count >= params.min_previous_green
        and strong_red
        and not hammer_like
        and white_above_yellow
        and _yellow_distance_ok(yellow_distance_pct, params)
        and _volume_ok(volume_ratio, params)
        and not _overheated(gap_open_pct, volume_ratio, params)
        and not _shrinking_limit(pct_change, volume_ratio, params)
    )
    return BrickTurnSnapshot(
        bool(passed),
        current_color,
        bool(color_flip),
        bool(strong_red),
        bool(hammer_like),
        previous_green_count,
        consecutive_red,
        bool(white_above_yellow),
        float(body_ratio),
        float(lower_wick_ratio),
        float(volume_ratio),
        float(gap_open_pct),
        float(yellow_distance_pct),
        bool(covers_previous_green),
        bool(cycle_ready),
    )


def _bar_stats(
    idx: int,
    open_vals: np.ndarray,
    high_vals: np.ndarray,
    low_vals: np.ndarray,
    close_vals: np.ndarray,
) -> tuple[float, float, float]:
    bar_range = max(high_vals[idx] - low_vals[idx], 1e-9)
    body = max(close_vals[idx] - open_vals[idx], 0.0)
    lower_wick = max(min(open_vals[idx], close_vals[idx]) - low_vals[idx], 0.0)
    pct_change = close_vals[idx] / close_vals[idx - 1] - 1.0 if close_vals[idx - 1] > 0 else np.nan
    return body / bar_range, lower_wick / bar_range, pct_change


def _volume_ratio(idx: int, volume_vals: np.ndarray, lookback: int) -> float:
    start = max(0, idx - lookback)
    ref = volume_vals[start:idx]
    ref = ref[ref > 0]
    if len(ref) == 0:
        return float("nan")
    return float(volume_vals[idx] / ref.mean())


def _count_backward(colors: np.ndarray, idx: int, target: str) -> int:
    count = 0
    while idx >= 0:
        if str(colors[idx]) != target:
            break
        count += 1
        idx -= 1
    return count


def _white_above_yellow(idx: int, white_vals: np.ndarray, yellow_vals: np.ndarray) -> bool:
    white = white_vals[idx]
    yellow = yellow_vals[idx]
    return bool(np.isfinite(white) and np.isfinite(yellow) and white > yellow)


def _yellow_distance(idx: int, close_vals: np.ndarray, yellow_vals: np.ndarray) -> float:
    yellow = yellow_vals[idx]
    if not np.isfinite(yellow) or yellow <= 0:
        return float("nan")
    return float(close_vals[idx] / yellow - 1.0)


def _yellow_distance_ok(distance: float, params: BrickTurnParams) -> bool:
    return bool(np.isfinite(distance) and distance <= params.max_yellow_distance_pct)


def _volume_ok(volume_ratio: float, params: BrickTurnParams) -> bool:
    return bool(
        np.isfinite(volume_ratio)
        and params.min_volume_ratio <= volume_ratio <= params.max_volume_ratio
    )


def _overheated(gap_open_pct: float, volume_ratio: float, params: BrickTurnParams) -> bool:
    return bool(gap_open_pct >= params.overheated_gap_pct and volume_ratio >= params.overheated_volume_ratio)


def _shrinking_limit(pct_change: float, volume_ratio: float, params: BrickTurnParams) -> bool:
    return bool(pct_change >= params.limit_up_pct and volume_ratio < params.min_limit_up_volume_ratio)
