"""
交易费用模块测试
"""
from __future__ import annotations

import pytest

from mytrading.backtest.costs import CostCalculator, TradingCosts


class TestTradingCosts:
    def test_default_costs(self):
        costs = TradingCosts()
        assert costs.commission_rate == 0.00025
        assert costs.commission_min == 5.0
        assert costs.stamp_tax_rate == 0.0005
        assert costs.transfer_fee_rate == 0.00001

    def test_custom_costs(self):
        costs = TradingCosts(
            commission_rate=0.0003,
            commission_min=10.0,
            stamp_tax_rate=0.001,
            transfer_fee_rate=0.00002,
        )
        assert costs.commission_rate == 0.0003
        assert costs.commission_min == 10.0


class TestCostCalculator:
    def test_buy_cost_normal(self):
        """正常买入费用：佣金 + 过户费"""
        calc = CostCalculator()
        # 买入 100000 元
        # 佣金: 100000 * 0.00025 = 25 元
        # 过户费: 100000 * 0.00001 = 1 元
        # 总计: 26 元
        cost = calc.calculate_buy_cost(100000)
        assert cost == pytest.approx(26.0)

    def test_buy_cost_min_commission(self):
        """小额买入触发最低佣金"""
        calc = CostCalculator()
        # 买入 1000 元
        # 佣金: max(1000 * 0.00025, 5) = max(0.25, 5) = 5 元
        # 过户费: 1000 * 0.00001 = 0.01 元
        # 总计: 5.01 元
        cost = calc.calculate_buy_cost(1000)
        assert cost == pytest.approx(5.01)

    def test_sell_cost_normal(self):
        """正常卖出费用：佣金 + 印花税 + 过户费"""
        calc = CostCalculator()
        # 卖出 100000 元
        # 佣金: 100000 * 0.00025 = 25 元
        # 印花税: 100000 * 0.0005 = 50 元
        # 过户费: 100000 * 0.00001 = 1 元
        # 总计: 76 元
        cost = calc.calculate_sell_cost(100000)
        assert cost == pytest.approx(76.0)

    def test_sell_cost_min_commission(self):
        """小额卖出触发最低佣金"""
        calc = CostCalculator()
        # 卖出 1000 元
        # 佣金: max(1000 * 0.00025, 5) = 5 元
        # 印花税: 1000 * 0.0005 = 0.5 元
        # 过户费: 1000 * 0.00001 = 0.01 元
        # 总计: 5.51 元
        cost = calc.calculate_sell_cost(1000)
        assert cost == pytest.approx(5.51)

    def test_round_trip_cost(self):
        """完整交易费用"""
        calc = CostCalculator()
        buy_amount = 100000
        sell_amount = 105000

        buy_cost = calc.calculate_buy_cost(buy_amount)
        sell_cost = calc.calculate_sell_cost(sell_amount)
        round_trip = calc.calculate_round_trip_cost(buy_amount, sell_amount)

        assert round_trip == pytest.approx(buy_cost + sell_cost)

    def test_custom_costs_calculator(self):
        """自定义费率"""
        costs = TradingCosts(
            commission_rate=0.0003,
            commission_min=0.0,  # 无最低佣金
            stamp_tax_rate=0.001,
            transfer_fee_rate=0.0,
        )
        calc = CostCalculator(costs)

        # 买入 10000 元
        # 佣金: 10000 * 0.0003 = 3 元
        buy_cost = calc.calculate_buy_cost(10000)
        assert buy_cost == pytest.approx(3.0)

        # 卖出 10000 元
        # 佣金: 10000 * 0.0003 = 3 元
        # 印花税: 10000 * 0.001 = 10 元
        sell_cost = calc.calculate_sell_cost(10000)
        assert sell_cost == pytest.approx(13.0)
