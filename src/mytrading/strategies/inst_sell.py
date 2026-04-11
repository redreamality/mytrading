# ABOUTME: 中小机构建仓法的卖出信号逻辑（部分止盈/白线卖出/S1卖出），从 inst_accumulation.py 提取。
"""
InstAccumulation 卖出信号：放飞减半 / 白线结束 / S1 全卖
"""
from __future__ import annotations

import pandas as pd

from mytrading.stoploss import PositionInfo, S1StopLoss


def should_take_partial_profit(
    position: PositionInfo,
    current_bar: pd.Series,
    history: pd.DataFrame,
    *,
    enable_trailing: bool,
    activate_profit: float,
    pullback_pct: float,
) -> tuple[bool, str]:
    """放飞止盈：达到激活盈利后，从峰值回撤则减半仓。"""
    if not enable_trailing:
        return False, ""

    if history.empty:
        return False, ""
    if history["date"].dtype == "object":
        held_history = history[history["date"] >= position.buy_date]
    else:
        held_history = history[history["date"] >= pd.Timestamp(position.buy_date)]
    if held_history.empty:
        return False, ""

    peak_price = float(held_history["high"].max())
    activation_price = position.buy_price * (1 + activate_profit)
    if peak_price < activation_price:
        return False, ""

    close_price = float(current_bar["close"])
    trail_price = peak_price * (1 - pullback_pct)
    if close_price < trail_price:
        return (
            True,
            f"放飞触发: {close_price:.2f} < {trail_price:.2f} "
            f"(峰值{peak_price:.2f}, 回撤{pullback_pct:.1%})",
        )
    return False, ""


def white_line_exit(
    current_bar: pd.Series,
    history: pd.DataFrame,
    *,
    period: int,
) -> tuple[bool, str]:
    """白线结束全卖：跌破 MA 均线。"""
    if len(history) < period:
        return False, ""
    white_line = float(history["close"].iloc[-period:].mean())
    close_price = float(current_bar["close"])
    if close_price < white_line:
        return True, f"白线结束全卖: {close_price:.2f} < MA{period} {white_line:.2f}"
    return False, ""


def s1_exit(
    position: PositionInfo,
    current_bar: pd.Series,
    history: pd.DataFrame,
    *,
    volume_ratio: float,
    drop_pct: float,
) -> tuple[bool, str]:
    """S1 出货信号全卖。"""
    s1 = S1StopLoss(volume_ratio=volume_ratio, drop_pct=drop_pct)
    hit, reason = s1.should_exit(position, current_bar, history)
    if hit:
        return True, f"S1全卖: {reason}"
    return False, ""
