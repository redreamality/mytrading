"""
长阳确认因子
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.factors.zhixing_lines import build_zhixing_line_snapshot
from mytrading.factors.bullish_breakout_quality import (
    BullishBreakoutQualitySnapshot,
    build_bullish_breakout_quality_snapshot,
)


@dataclass(frozen=True)
class BullishBreakoutSnapshot:
    passed: bool
    close_price: float
    pct_change: float
    upper_wick_pct: float
    volume_ratio: float
    white_line: float
    quality: BullishBreakoutQualitySnapshot | None = None


def build_bullish_breakout_snapshot(
    hist: pd.DataFrame,
    *,
    up_pct_threshold: float,
    upper_wick_pct_max: float,
    vol_lookback_n: int,
    vol_multiple: float,
    require_bullish_close: bool,
    ignore_zero_volume: bool,
    close_lt_zxdq_mult: float,
    line_source: str = "zxdq",
    vol_multiple_max: float | None = None,
    max_kdj_j: float | None = None,
    prev_j_max: float | None = None,
    prev_j_lookback: int = 10,
    require_j_turn_up: bool = False,
    require_zhixing_right_side: bool = False,
    price_position_lookback: int = 120,
    max_price_position: float | None = None,
) -> BullishBreakoutSnapshot:
    if hist is None or hist.empty or len(hist) < (vol_lookback_n + 2):
        return _snapshot(False)

    ordered = hist.sort_values("date").copy()
    today = ordered.iloc[-1]
    prev = ordered.iloc[-2]
    open_price = float(today["open"])
    high_price = float(today["high"])
    low_price = float(today["low"])
    close_price = float(today["close"])
    current_volume = float(today["volume"])
    prev_close = float(prev["close"])
    if prev_close <= 0 or close_price <= 0 or high_price < max(open_price, close_price) or low_price > min(open_price, close_price):
        return _snapshot(False, close_price=close_price)
    if require_bullish_close and close_price < open_price:
        return _snapshot(False, close_price=close_price)

    pct_change = close_price / prev_close - 1.0
    upper_wick_pct = (high_price - max(open_price, close_price)) / max(open_price, close_price)
    volume_hist = ordered["volume"].iloc[-(vol_lookback_n + 1) : -1].astype(float)
    if ignore_zero_volume:
        volume_hist = volume_hist.replace(0, np.nan).dropna()
    if len(volume_hist) < max(3, int(vol_lookback_n * 0.6)):
        return _snapshot(False, close_price=close_price, pct_change=pct_change, upper_wick_pct=upper_wick_pct)

    avg_volume = float(volume_hist.mean())
    volume_ratio = current_volume / avg_volume if avg_volume > 0 else float("nan")
    quality = build_bullish_breakout_quality_snapshot(
        ordered,
        line_source=line_source,
        close_lt_line_mult=close_lt_zxdq_mult,
        volume_ratio=volume_ratio,
        vol_multiple_max=vol_multiple_max,
        max_kdj_j=max_kdj_j,
        prev_j_max=prev_j_max,
        prev_j_lookback=prev_j_lookback,
        require_j_turn_up=require_j_turn_up,
        require_zhixing_right_side=require_zhixing_right_side,
        price_position_lookback=price_position_lookback,
        max_price_position=max_price_position,
    )
    fallback_line = build_zhixing_line_snapshot(ordered)
    white_line = quality.white_line if np.isfinite(quality.white_line) else (
        float("nan") if fallback_line is None else fallback_line.white_line
    )
    passed = (
        pct_change > up_pct_threshold
        and upper_wick_pct < upper_wick_pct_max
        and np.isfinite(volume_ratio)
        and volume_ratio >= vol_multiple
        and quality.passed
    )
    return BullishBreakoutSnapshot(
        passed=passed,
        close_price=close_price,
        pct_change=pct_change,
        upper_wick_pct=upper_wick_pct,
        volume_ratio=volume_ratio,
        white_line=white_line,
        quality=quality,
    )


def _snapshot(
    passed: bool,
    *,
    close_price: float = float("nan"),
    pct_change: float = float("nan"),
    upper_wick_pct: float = float("nan"),
) -> BullishBreakoutSnapshot:
    return BullishBreakoutSnapshot(passed, close_price, pct_change, upper_wick_pct, float("nan"), float("nan"))
