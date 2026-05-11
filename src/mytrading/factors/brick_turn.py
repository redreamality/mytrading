"""砖型图绿转红因子"""
from __future__ import annotations

import pandas as pd

from mytrading.factors.brick_turn_evaluator import (
    build_brick_colors,
    evaluate_brick_turn_at,
)
from mytrading.factors.brick_turn_types import (
    BrickTurnParams,
    BrickTurnSnapshot,
    failed_brick_turn_snapshot,
)
from mytrading.indicators import compute_zx_lines


def build_brick_turn_snapshot(
    hist: pd.DataFrame,
    *,
    params: BrickTurnParams | None = None,
) -> BrickTurnSnapshot:
    if hist.empty or len(hist) < 3:
        return failed_brick_turn_snapshot()

    ordered = hist.sort_values("date").copy()
    open_vals = ordered["open"].to_numpy(dtype=float)
    high_vals = ordered["high"].to_numpy(dtype=float)
    low_vals = ordered["low"].to_numpy(dtype=float)
    close_vals = ordered["close"].to_numpy(dtype=float)
    volume_vals = ordered["volume"].to_numpy(dtype=float)
    white_vals, yellow_vals = compute_zx_lines(ordered)
    return evaluate_brick_turn_at(
        len(ordered) - 1,
        open_vals,
        high_vals,
        low_vals,
        close_vals,
        volume_vals,
        build_brick_colors(open_vals, close_vals),
        white_vals.to_numpy(dtype=float),
        yellow_vals.to_numpy(dtype=float),
        params=params or BrickTurnParams(),
    )


__all__ = [
    "BrickTurnParams",
    "BrickTurnSnapshot",
    "build_brick_colors",
    "build_brick_turn_snapshot",
    "evaluate_brick_turn_at",
]
