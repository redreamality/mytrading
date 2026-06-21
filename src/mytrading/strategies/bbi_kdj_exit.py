"""稳定版少妇战法退出规则。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from mytrading.factors.profit_activation import (
    DEFAULT_POST_RISE_EXIT_ACTIVATE_PROFIT,
    post_rise_exit_activated,
)
from mytrading.indicators import compute_bbi, compute_kdj
from mytrading.stoploss import PositionInfo


def stable_lady_sell_signal(
    position: PositionInfo,
    current_bar: pd.Series,
    history: pd.DataFrame,
    *,
    max_window: int,
    profit_bbi_distance_pct: float,
    profit_j_threshold: float,
) -> tuple[bool, str] | tuple[bool, str, float]:
    if len(history) < 24:
        return False, ""

    hist = history.tail(max_window + 20).copy()
    hist["BBI"] = compute_bbi(hist)
    kdj = compute_kdj(hist)

    two_below = _two_consecutive_below_bbi(hist, position.buy_date)
    if two_below:
        activated = post_rise_exit_activated(
            position,
            history,
            activate_profit=float(
                position.entry_context.get(
                    "post_rise_exit_activate_profit",
                    DEFAULT_POST_RISE_EXIT_ACTIVATE_PROFIT,
                )
            ),
        )
        if activated:
            close_price = float(current_bar["close"])
            bbi_value = float(hist["BBI"].iloc[-1])
            return True, f"策略卖出: 连续2日跌破BBI ({close_price:.2f} < {bbi_value:.2f})"

    trim = _profit_trim_signal(
        position,
        hist,
        kdj,
        profit_bbi_distance_pct=profit_bbi_distance_pct,
        profit_j_threshold=profit_j_threshold,
    )
    if trim is not None:
        return trim
    return False, ""


def _two_consecutive_below_bbi(hist: pd.DataFrame, buy_date) -> bool:
    recent = hist[["close", "BBI"]].tail(2).dropna()
    if len(recent) < 2:
        return False
    dates = hist["date"].tail(2)
    if dates.dtype == "object":
        held_mask = dates >= buy_date
    else:
        held_mask = dates >= pd.Timestamp(buy_date)
    if not bool(held_mask.all()):
        return False
    return bool((recent["close"].astype(float) < recent["BBI"].astype(float)).all())


def _profit_trim_signal(
    position: PositionInfo,
    hist: pd.DataFrame,
    kdj: pd.DataFrame,
    *,
    profit_bbi_distance_pct: float,
    profit_j_threshold: float,
) -> tuple[bool, str, float] | None:
    close_price = float(hist["close"].iloc[-1])
    bbi_value = float(hist["BBI"].iloc[-1])
    j_value = float(kdj["J"].iloc[-1])
    if not np.isfinite(bbi_value) or bbi_value <= 0 or not np.isfinite(j_value):
        return None

    distance_pct = close_price / bbi_value - 1
    if distance_pct < profit_bbi_distance_pct or j_value < profit_j_threshold:
        return None

    context = position.entry_context
    if not context.get("lady_first_trim_done", False):
        context["lady_first_trim_done"] = True
        return True, f"少妇减仓: 远离BBI {distance_pct:.2%} 且 J={j_value:.2f}，先减半。", 0.5
    if not context.get("lady_second_trim_done", False):
        context["lady_second_trim_done"] = True
        return True, f"少妇再减仓: 再次远离BBI {distance_pct:.2%} 且 J={j_value:.2f}。", 0.5
    return None
