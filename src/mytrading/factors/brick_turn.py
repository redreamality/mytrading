"""
砖型图绿转红近似因子
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from mytrading.factors.zhixing_lines import build_zhixing_line_snapshot


@dataclass(frozen=True)
class BrickTurnSnapshot:
    passed: bool
    color_flip: bool
    strong_red: bool
    consecutive_red: int
    white_above_yellow: bool


def build_brick_turn_snapshot(hist: pd.DataFrame) -> BrickTurnSnapshot:
    if hist.empty or len(hist) < 3:
        return BrickTurnSnapshot(False, False, False, 0, False)

    ordered = hist.sort_values("date").copy()
    diffs = ordered["close"].astype(float).diff()
    colors = diffs.apply(lambda value: "red" if value >= 0 else "green")
    current_color = colors.iloc[-1]
    previous_color = colors.iloc[-2]
    consecutive_red = _count_consecutive(colors, "red")
    latest = ordered.iloc[-1]
    bar_range = max(float(latest["high"]) - float(latest["low"]), 1e-9)
    body = max(float(latest["close"]) - float(latest["open"]), 0.0)
    strong_red = body / bar_range >= (2 / 3)
    line_snapshot = build_zhixing_line_snapshot(ordered)
    white_above_yellow = bool(line_snapshot and line_snapshot.white_above_yellow)
    color_flip = previous_color == "green" and current_color == "red"
    passed = color_flip and strong_red and white_above_yellow
    return BrickTurnSnapshot(passed, color_flip, strong_red, consecutive_red, white_above_yellow)


def _count_consecutive(colors: pd.Series, target: str) -> int:
    count = 0
    for color in reversed(colors.tolist()):
        if color != target:
            break
        count += 1
    return count
