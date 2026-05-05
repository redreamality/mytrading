"""
B3 基础版因子
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class B3BasicSnapshot:
    passed: bool
    lead_pct_change: float
    follow_volume_ratio: float
    hold_above_midpoint: bool


def build_b3_basic_snapshot(
    hist: pd.DataFrame,
    *,
    lead_min_pct_change: float = 0.04,
    follow_max_volume_ratio: float = 0.85,
) -> B3BasicSnapshot:
    if hist.empty or len(hist) < 2:
        return B3BasicSnapshot(False, float("nan"), float("nan"), False)

    ordered = hist.sort_values("date").copy()
    lead = ordered.iloc[-2]
    follow = ordered.iloc[-1]
    lead_open = float(lead["open"])
    lead_close = float(lead["close"])
    lead_prev_close = float(ordered.iloc[-3]["close"]) if len(ordered) >= 3 else lead_open
    lead_pct_change = lead_close / lead_prev_close - 1.0 if lead_prev_close > 0 else float("nan")
    midpoint = (lead_open + lead_close) / 2
    follow_volume_ratio = float(follow["volume"]) / float(lead["volume"]) if float(lead["volume"]) > 0 else float("nan")
    hold_above_midpoint = float(follow["close"]) >= midpoint and float(follow["low"]) >= min(midpoint, float(follow["close"]))
    passed = (
        lead_pct_change >= lead_min_pct_change
        and float(follow["volume"]) > 0
        and follow_volume_ratio <= follow_max_volume_ratio
        and hold_above_midpoint
    )
    return B3BasicSnapshot(passed, lead_pct_change, follow_volume_ratio, hold_above_midpoint)
