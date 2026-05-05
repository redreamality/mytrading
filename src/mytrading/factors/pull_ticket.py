"""
补票 / 单针下30 因子
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators import compute_kdj, compute_rsi


@dataclass(frozen=True)
class PullTicketSnapshot:
    passed: bool
    rsi_value: float
    k_value: float
    k_prev: float


def build_pull_ticket_snapshot(
    hist: pd.DataFrame,
    *,
    rsi_threshold: float = 80.0,
    k_threshold: float = 30.0,
) -> PullTicketSnapshot:
    if hist.empty or len(hist) < 2:
        return PullTicketSnapshot(False, float("nan"), float("nan"), float("nan"))

    ordered = hist.sort_values("date").copy()
    rsi = compute_rsi(ordered)
    kdj = compute_kdj(ordered)
    rsi_value = float(rsi.iloc[-1])
    k_value = float(kdj["K"].iloc[-1])
    k_prev = float(kdj["K"].iloc[-2])
    passed = (
        np.isfinite(rsi_value)
        and rsi_value > rsi_threshold
        and k_prev >= k_threshold
        and k_value < k_threshold
    )
    return PullTicketSnapshot(passed, rsi_value, k_value, k_prev)
