"""
B2 确认阳线因子
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators import compute_kdj
from mytrading.indicators.zx_lines import compute_zx_lines


@dataclass(frozen=True)
class B2ConfirmationSnapshot:
    passed: bool
    pct_change: float
    j_value: float
    volume_ratio: float
    upper_wick_pct: float
    white_above_yellow: bool
    close_above_yellow: bool


def build_b2_confirmation_snapshot(
    hist: pd.DataFrame,
    *,
    min_pct_change: float = 0.04,
    max_j_value: float = 55.0,
    min_volume_ratio: float = 1.0,
    max_upper_wick_pct: float = 0.02,
    require_zx_uptrend: bool = True,
) -> B2ConfirmationSnapshot:
    if hist.empty or len(hist) < 2:
        return _failed_snapshot()

    ordered = hist.sort_values("date").copy()
    current = ordered.iloc[-1]
    prev = ordered.iloc[-2]
    prev_close = float(prev["close"])
    open_price = float(current["open"])
    high_price = float(current["high"])
    close_price = float(current["close"])
    pct_change = close_price / prev_close - 1.0 if prev_close > 0 else float("nan")
    if not np.isfinite(pct_change):
        return _failed_snapshot(pct_change=pct_change)

    upper_wick_pct = (high_price - max(open_price, close_price)) / max(open_price, close_price)
    vol_ref = float(ordered["volume"].iloc[-2])
    volume_ratio = float(current["volume"]) / vol_ref if vol_ref > 0 else float("nan")
    kdj = compute_kdj(ordered)
    j_value = float(kdj["J"].iloc[-1])

    white_above_yellow, close_above_yellow = _evaluate_zx_uptrend(ordered, close_price)
    zx_ok = (white_above_yellow and close_above_yellow) if require_zx_uptrend else True

    passed = (
        close_price >= open_price
        and pct_change >= min_pct_change
        and j_value < max_j_value
        and np.isfinite(volume_ratio)
        and volume_ratio >= min_volume_ratio
        and upper_wick_pct <= max_upper_wick_pct
        and zx_ok
    )
    return B2ConfirmationSnapshot(
        passed=passed,
        pct_change=pct_change,
        j_value=j_value,
        volume_ratio=volume_ratio,
        upper_wick_pct=upper_wick_pct,
        white_above_yellow=white_above_yellow,
        close_above_yellow=close_above_yellow,
    )


def _evaluate_zx_uptrend(
    ordered: pd.DataFrame, close_price: float,
) -> tuple[bool, bool]:
    """白线>黄线 且 收盘价>黄线，确认中长期趋势向上。"""
    zxdq, zxdkx = compute_zx_lines(ordered)
    white = float(zxdq.iloc[-1]) if len(zxdq) else float("nan")
    yellow = float(zxdkx.iloc[-1]) if len(zxdkx) else float("nan")
    if not np.isfinite(white) or not np.isfinite(yellow):
        return (False, False)
    return (white > yellow, close_price > yellow)


def _failed_snapshot(pct_change: float = float("nan")) -> B2ConfirmationSnapshot:
    return B2ConfirmationSnapshot(
        passed=False,
        pct_change=pct_change,
        j_value=float("nan"),
        volume_ratio=float("nan"),
        upper_wick_pct=float("nan"),
        white_above_yellow=False,
        close_above_yellow=False,
    )
