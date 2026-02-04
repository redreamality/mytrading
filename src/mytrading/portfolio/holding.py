"""
持仓数据结构

定义 Holding（当前持仓）和 ClosedTrade（已平仓交易）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mytrading.stoploss.base import PositionInfo


@dataclass
class Holding:
    """
    持仓信息

    统一表示当前持有的股票仓位，包含入场信息和实时状态
    """

    code: str
    buy_date: date
    buy_price: float
    shares: int
    entry_context: dict = field(default_factory=dict)
    strategy_name: str = ""
    current_price: float = 0.0
    highest_price: float = 0.0

    def __post_init__(self) -> None:
        if self.current_price == 0.0:
            self.current_price = self.buy_price
        if self.highest_price == 0.0:
            self.highest_price = self.buy_price

    @property
    def cost_basis(self) -> float:
        """持仓成本"""
        return self.buy_price * self.shares

    @property
    def market_value(self) -> float:
        """当前市值"""
        return self.current_price * self.shares

    @property
    def unrealized_pnl(self) -> float:
        """未实现盈亏"""
        return self.market_value - self.cost_basis

    @property
    def unrealized_pnl_pct(self) -> float:
        """未实现盈亏百分比"""
        if self.cost_basis == 0:
            return 0.0
        return self.unrealized_pnl / self.cost_basis

    def update_price(self, price: float) -> None:
        """更新当前价格和最高价"""
        self.current_price = price
        if price > self.highest_price:
            self.highest_price = price

    def to_position_info(self) -> PositionInfo:
        """转换为 PositionInfo（兼容止损模块）"""
        from mytrading.stoploss.base import PositionInfo

        return PositionInfo(
            code=self.code,
            buy_date=self.buy_date,
            buy_price=self.buy_price,
            shares=self.shares,
            entry_context=self.entry_context,
        )


@dataclass
class ClosedTrade:
    """
    已平仓交易记录

    记录完整的交易信息，包括买卖价格、费用和收益
    """

    code: str
    buy_date: date
    sell_date: date
    buy_price: float
    sell_price: float
    shares: int
    return_pct: float
    holding_days: int
    exit_reason: str
    strategy_name: str = ""
    buy_cost: float = 0.0
    sell_cost: float = 0.0

    @property
    def gross_pnl(self) -> float:
        """毛利润（不含费用）"""
        return (self.sell_price - self.buy_price) * self.shares

    @property
    def total_cost(self) -> float:
        """总交易费用"""
        return self.buy_cost + self.sell_cost

    @property
    def net_pnl(self) -> float:
        """净利润（扣除费用）"""
        return self.gross_pnl - self.total_cost
