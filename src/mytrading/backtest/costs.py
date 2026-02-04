"""
A股交易费用模块
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TradingCosts:
    """A股交易费用配置"""

    commission_rate: float = 0.00025  # 佣金费率 0.025%
    commission_min: float = 5.0  # 最低佣金 5元
    stamp_tax_rate: float = 0.0005  # 印花税 0.05%（仅卖出）
    transfer_fee_rate: float = 0.00001  # 过户费 0.001%（双向）


class CostCalculator:
    """费用计算器"""

    def __init__(self, costs: TradingCosts | None = None) -> None:
        self.costs = costs or TradingCosts()

    def calculate_buy_cost(self, amount: float) -> float:
        """
        计算买入费用

        Parameters
        ----------
        amount : float
            买入金额

        Returns
        -------
        float
            买入总费用（佣金 + 过户费）
        """
        commission = max(amount * self.costs.commission_rate, self.costs.commission_min)
        transfer = amount * self.costs.transfer_fee_rate
        return commission + transfer

    def calculate_sell_cost(self, amount: float) -> float:
        """
        计算卖出费用

        Parameters
        ----------
        amount : float
            卖出金额

        Returns
        -------
        float
            卖出总费用（佣金 + 印花税 + 过户费）
        """
        commission = max(amount * self.costs.commission_rate, self.costs.commission_min)
        stamp_tax = amount * self.costs.stamp_tax_rate
        transfer = amount * self.costs.transfer_fee_rate
        return commission + stamp_tax + transfer

    def calculate_round_trip_cost(self, buy_amount: float, sell_amount: float) -> float:
        """
        计算一笔完整交易的总费用

        Parameters
        ----------
        buy_amount : float
            买入金额
        sell_amount : float
            卖出金额

        Returns
        -------
        float
            总费用
        """
        return self.calculate_buy_cost(buy_amount) + self.calculate_sell_cost(sell_amount)
