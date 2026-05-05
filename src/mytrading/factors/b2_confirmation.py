"""
B2 确认阳线因子
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators import compute_kdj


@dataclass(frozen=True)
class B2ConfirmationSnapshot:
    passed: bool
    pct_change: float
    j_value: float
    volume_ratio: float
    upper_wick_pct: float


def build_b2_confirmation_snapshot(
    hist: pd.DataFrame,
    *,
    min_pct_change: float = 0.04,
    max_j_value: float = 55.0,
    min_volume_ratio: float = 1.0,
    max_upper_wick_pct: float = 0.02,
) -> B2ConfirmationSnapshot:
    if hist.empty or len(hist) < 2:
        return B2ConfirmationSnapshot(False, float("nan"), float("nan"), float("nan"), float("nan"))

    ordered = hist.sort_values("date").copy()
    current = ordered.iloc[-1]
    prev = ordered.iloc[-2]
    prev_close = float(prev["close"])
    open_price = float(current["open"])
    high_price = float(current["high"])
    close_price = float(current["close"])
    pct_change = close_price / prev_close - 1.0 if prev_close > 0 else float("nan")
    if not np.isfinite(pct_change):
        return B2ConfirmationSnapshot(False, pct_change, float("nan"), float("nan"), float("nan"))

    upper_wick_pct = (high_price - max(open_price, close_price)) / max(open_price, close_price)
    vol_ref = float(ordered["volume"].iloc[-2])
    volume_ratio = float(current["volume"]) / vol_ref if vol_ref > 0 else float("nan")
    kdj = compute_kdj(ordered)
    j_value = float(kdj["J"].iloc[-1])
    passed = (
        close_price >= open_price
        and pct_change >= min_pct_change
        and j_value < max_j_value
        and np.isfinite(volume_ratio)
        and volume_ratio >= min_volume_ratio
        and upper_wick_pct <= max_upper_wick_pct
    )
    return B2ConfirmationSnapshot(passed, pct_change, j_value, volume_ratio, upper_wick_pct)
