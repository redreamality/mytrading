"""
内置止损条件实现
"""
from __future__ import annotations

import pandas as pd

from mytrading.stoploss.base import PositionInfo, StopLossCondition


class PriceStopLoss(StopLossCondition):
    """
    价格止损：跌破基准价-缓冲

    基准价默认使用 entry_context 中的 entry_low（买入日最低价）
    """

    def __init__(self, buffer_pct: float = 0.01, use_close: bool = True) -> None:
        """
        Parameters
        ----------
        buffer_pct : float
            缓冲比例，默认 1%
        use_close : bool
            True=收盘确认, False=盘中触发（使用最低价）
        """
        self.buffer_pct = buffer_pct
        self.use_close = use_close

    def should_exit(
        self, position: PositionInfo, current_bar: pd.Series, history: pd.DataFrame
    ) -> tuple[bool, str]:
        entry_low = position.entry_context.get("entry_low", position.buy_price)
        stop_price = entry_low * (1 - self.buffer_pct)

        check_price = current_bar["close"] if self.use_close else current_bar["low"]

        if check_price < stop_price:
            return True, f"价格止损: {check_price:.2f} < {stop_price:.2f}"
        return False, ""

    def __repr__(self) -> str:
        return f"PriceStopLoss(buffer_pct={self.buffer_pct}, use_close={self.use_close})"


class TimeStopLoss(StopLossCondition):
    """
    时间止损：N天不涨就离场
    """

    def __init__(self, max_days: int = 3, min_profit: float = 0.0) -> None:
        """
        Parameters
        ----------
        max_days : int
            最大持仓天数
        min_profit : float
            最低盈利要求，低于此值触发止损
        """
        self.max_days = max_days
        self.min_profit = min_profit

    def should_exit(
        self, position: PositionInfo, current_bar: pd.Series, history: pd.DataFrame
    ) -> tuple[bool, str]:
        # 计算持仓天数
        current_date = current_bar["date"]
        if hasattr(current_date, "date"):
            current_date = current_date.date()

        buy_date = position.buy_date
        if hasattr(buy_date, "date"):
            buy_date = buy_date.date()

        # 从历史数据中计算交易日数
        hist_dates = history["date"].apply(
            lambda x: x.date() if hasattr(x, "date") else x
        )
        holding_days = len(hist_dates[(hist_dates > buy_date) & (hist_dates <= current_date)])

        if holding_days >= self.max_days:
            current_price = current_bar["close"]
            profit_pct = (current_price - position.buy_price) / position.buy_price

            if profit_pct < self.min_profit:
                return True, f"时间止损: 持仓{holding_days}天, 收益{profit_pct:.2%} < {self.min_profit:.2%}"
        return False, ""

    def __repr__(self) -> str:
        return f"TimeStopLoss(max_days={self.max_days}, min_profit={self.min_profit})"


class S1StopLoss(StopLossCondition):
    """
    S1出货信号止损：加速后放天量大阴线
    """

    def __init__(self, volume_ratio: float = 2.0, drop_pct: float = 0.03) -> None:
        """
        Parameters
        ----------
        volume_ratio : float
            相对 MA(vol, 5) 的倍数
        drop_pct : float
            阴线跌幅阈值
        """
        self.volume_ratio = volume_ratio
        self.drop_pct = drop_pct

    def should_exit(
        self, position: PositionInfo, current_bar: pd.Series, history: pd.DataFrame
    ) -> tuple[bool, str]:
        if len(history) < 6:
            return False, ""

        # 计算成交量 MA5
        vol_ma5 = history["volume"].iloc[-6:-1].mean()
        if vol_ma5 <= 0:
            return False, ""

        current_vol = current_bar["volume"]
        vol_ratio = current_vol / vol_ma5

        # 检查是否放量
        if vol_ratio < self.volume_ratio:
            return False, ""

        # 检查是否大阴线
        open_price = current_bar["open"]
        close_price = current_bar["close"]

        if open_price <= 0:
            return False, ""

        drop = (open_price - close_price) / open_price

        if drop >= self.drop_pct:
            return True, f"S1出货信号: 量比{vol_ratio:.1f}x, 跌幅{drop:.2%}"
        return False, ""

    def __repr__(self) -> str:
        return f"S1StopLoss(volume_ratio={self.volume_ratio}, drop_pct={self.drop_pct})"


class OpenPriceStopLoss(StopLossCondition):
    """
    开盘价止损：跌破买入日阳线开盘价
    """

    def __init__(self, use_close: bool = True) -> None:
        """
        Parameters
        ----------
        use_close : bool
            True=收盘确认, False=盘中触发
        """
        self.use_close = use_close

    def should_exit(
        self, position: PositionInfo, current_bar: pd.Series, history: pd.DataFrame
    ) -> tuple[bool, str]:
        entry_open = position.entry_context.get("entry_open", position.buy_price)

        check_price = current_bar["close"] if self.use_close else current_bar["low"]

        if check_price < entry_open:
            return True, f"开盘价止损: {check_price:.2f} < {entry_open:.2f}"
        return False, ""

    def __repr__(self) -> str:
        return f"OpenPriceStopLoss(use_close={self.use_close})"


class MAStopLoss(StopLossCondition):
    """
    均线止损：跌破指定均线
    """

    def __init__(self, ma_period: int = 20, use_close: bool = True) -> None:
        """
        Parameters
        ----------
        ma_period : int
            均线周期
        use_close : bool
            True=收盘确认, False=盘中触发
        """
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
        """
        Parameters
        ----------
        activate_profit : float
            激活放飞止盈所需的最小盈利比例（相对买入价）
        pullback_pct : float
            从持仓期间峰值回撤的触发比例
        use_close : bool
            True=收盘确认, False=盘中触发（使用最低价）
        """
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
