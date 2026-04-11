# ABOUTME: MAStopLoss 和 TrailingStopLoss 止损条件，从 conditions.py 拆分。
"""
均线止损与放飞止盈条件
"""
from __future__ import annotations

import pandas as pd

from mytrading.stoploss.base import PositionInfo, StopLossCondition


class MAStopLoss(StopLossCondition):
    """
    均线止损：跌破指定均线
    """

    def __init__(self, ma_period: int = 20, use_close: bool = True) -> None:
        self.ma_period = ma_period
        self.use_close = use_close

    def should_exit(
        self, position: PositionInfo, current_bar: pd.Series, history: pd.DataFrame
    ) -> tuple[bool, str]:
        if len(history) < self.ma_period:
            return False, ""

        ma_value = history["close"].iloc[-self.ma_period :].mean()
        check_price = current_bar["close"] if self.use_close else current_bar["low"]

        if check_price < ma_value:
            return True, f"MA{self.ma_period}止损: {check_price:.2f} < {ma_value:.2f}"
        return False, ""

    def __repr__(self) -> str:
        return f"MAStopLoss(ma_period={self.ma_period}, use_close={self.use_close})"


class TrailingStopLoss(StopLossCondition):
    """
    放飞止盈：达到最小盈利后，按峰值回撤比例退出
    """

    def __init__(
        self,
        activate_profit: float = 0.05,
        pullback_pct: float = 0.03,
        use_close: bool = True,
    ) -> None:
        self.activate_profit = activate_profit
        self.pullback_pct = pullback_pct
        self.use_close = use_close

    def should_exit(
        self, position: PositionInfo, current_bar: pd.Series, history: pd.DataFrame
    ) -> tuple[bool, str]:
        if history.empty:
            return False, ""

        # 仅用开仓以来的数据计算峰值，避免历史高点干扰放飞触发
        if history["date"].dtype == "object":
            held_history = history[history["date"] >= position.buy_date]
        else:
            held_history = history[history["date"] >= pd.Timestamp(position.buy_date)]

        if held_history.empty:
            return False, ""

        peak_price = float(held_history["high"].max())
        activation_price = position.buy_price * (1 + self.activate_profit)
        if peak_price < activation_price:
            return False, ""

        check_price = float(current_bar["close"] if self.use_close else current_bar["low"])
        trail_price = peak_price * (1 - self.pullback_pct)
        if check_price < trail_price:
            return True, (
                f"放飞止盈: {check_price:.2f} < {trail_price:.2f} "
                f"(峰值{peak_price:.2f}, 回撤{self.pullback_pct:.1%})"
            )
        return False, ""

    def __repr__(self) -> str:
        return (
            "TrailingStopLoss("
            f"activate_profit={self.activate_profit}, "
            f"pullback_pct={self.pullback_pct}, "
            f"use_close={self.use_close}"
            ")"
        )
