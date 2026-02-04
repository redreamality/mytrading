"""
组合快照

记录某一时刻的投资组合状态
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mytrading.portfolio.holding import Holding


@dataclass
class PortfolioSnapshot:
    """
    投资组合快照

    记录某一时刻的现金、持仓和组合指标
    """

    date: date
    cash: float
    holdings: dict[str, Holding] = field(default_factory=dict)

    @property
    def total_market_value(self) -> float:
        """持仓总市值"""
        return sum(h.market_value for h in self.holdings.values())

    @property
    def total_equity(self) -> float:
        """总权益（现金 + 市值）"""
        return self.cash + self.total_market_value

    @property
    def position_count(self) -> int:
        """持仓数量"""
        return len(self.holdings)

    @property
    def total_position_ratio(self) -> float:
        """总仓位比例"""
        equity = self.total_equity
        if equity <= 0:
            return 0.0
        return self.total_market_value / equity

    def get_position_weight(self, code: str) -> float:
        """获取单只股票的仓位权重"""
        if code not in self.holdings:
            return 0.0
        equity = self.total_equity
        if equity <= 0:
            return 0.0
        return self.holdings[code].market_value / equity
