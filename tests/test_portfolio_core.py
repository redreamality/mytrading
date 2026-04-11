"""
Portfolio 核心测试
"""
from __future__ import annotations

from datetime import date

import pytest

from mytrading.portfolio import (
    Portfolio,
    RiskConfig,
    RiskManager,
    TradeStatus,
)
from mytrading.backtest.costs import CostCalculator, TradingCosts


class TestPortfolio:
    def test_portfolio_creation(self):
        portfolio = Portfolio(initial_cash=100000.0)
        assert portfolio.cash == 100000.0
        assert portfolio.total_equity == 100000.0
        assert portfolio.position_count == 0

    def test_portfolio_open_position(self):
        portfolio = Portfolio(initial_cash=100000.0)
        result = portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )
        assert result.success
        assert result.status == TradeStatus.SUCCESS
        assert portfolio.position_count == 1
        assert portfolio.has_position("000001")
        assert portfolio.cash == 90000.0

    def test_portfolio_open_position_with_cost(self):
        cost_calculator = CostCalculator(TradingCosts(commission_rate=0.001))
        portfolio = Portfolio(
            initial_cash=100000.0,
            cost_calculator=cost_calculator,
        )
        result = portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )
        assert result.success
        assert result.cost > 0
        # 10000 + 佣金
        assert portfolio.cash < 90000.0

    def test_portfolio_close_position(self):
        portfolio = Portfolio(initial_cash=100000.0)
        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )

        result = portfolio.close_position(
            code="000001",
            sell_date=date(2024, 1, 10),
            sell_price=12.0,
            exit_reason="止盈",
        )
        assert result.success
        assert result.trade is not None
        assert result.trade.return_pct == pytest.approx(0.2)
        assert portfolio.position_count == 0
        assert not portfolio.has_position("000001")
        assert portfolio.cash == 102000.0

    def test_portfolio_close_nonexistent(self):
        portfolio = Portfolio(initial_cash=100000.0)
        result = portfolio.close_position(
            code="000001",
            sell_date=date(2024, 1, 10),
            sell_price=12.0,
        )
        assert not result.success
        assert result.status == TradeStatus.FAILED

    def test_portfolio_close_all(self):
        portfolio = Portfolio(initial_cash=100000.0)
        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )
        portfolio.open_position(
            code="000002",
            buy_date=date(2024, 1, 1),
            buy_price=20.0,
            shares=500,
            skip_risk_check=True,
        )

        results = portfolio.close_all(
            sell_date=date(2024, 1, 10),
            prices={"000001": 12.0, "000002": 22.0},
            exit_reason="清仓",
        )
        assert len(results) == 2
        assert all(r.success for r in results)
        assert portfolio.position_count == 0

    def test_portfolio_update_prices(self):
        portfolio = Portfolio(initial_cash=100000.0)
        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )

        portfolio.update_prices({"000001": 12.0})
        holding = portfolio.get_holding("000001")
        assert holding is not None
        assert holding.current_price == 12.0
        assert holding.highest_price == 12.0

    def test_portfolio_take_snapshot(self):
        portfolio = Portfolio(initial_cash=100000.0)
        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )

        snapshot = portfolio.take_snapshot(date(2024, 1, 5))
        assert snapshot.date == date(2024, 1, 5)
        assert snapshot.cash == 90000.0
        assert "000001" in snapshot.holdings

    def test_portfolio_equity_curve(self):
        portfolio = Portfolio(initial_cash=100000.0)
        portfolio.take_snapshot(date(2024, 1, 1))

        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 2),
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )
        portfolio.take_snapshot(date(2024, 1, 2))

        portfolio.update_prices({"000001": 12.0})
        portfolio.take_snapshot(date(2024, 1, 3))

        curve = portfolio.get_equity_curve()
        assert len(curve) == 3
        assert curve[0] == 100000.0
        assert curve[1] == 100000.0  # 买入后总权益不变
        assert curve[2] == 102000.0  # 涨了 2000

    def test_portfolio_drawdown(self):
        portfolio = Portfolio(initial_cash=100000.0)
        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=5000,
            skip_risk_check=True,
        )
        # 初始权益 100000，峰值 100000
        assert portfolio.peak_equity == 100000.0
        assert portfolio.current_drawdown == 0.0

        # 价格上涨
        portfolio.update_prices({"000001": 12.0})
        # 权益 = 50000 + 60000 = 110000
        assert portfolio.peak_equity == 110000.0

        # 价格下跌
        portfolio.update_prices({"000001": 10.0})
        # 权益 = 50000 + 50000 = 100000
        # 回撤 = (110000 - 100000) / 110000 ≈ 0.0909
        assert portfolio.current_drawdown == pytest.approx(10000 / 110000)

    def test_portfolio_position_weight(self):
        portfolio = Portfolio(initial_cash=100000.0)
        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=2000,
            skip_risk_check=True,
        )
        # 持仓市值 20000，总权益 100000
        assert portfolio.get_position_weight("000001") == pytest.approx(0.2)
        assert portfolio.total_position_ratio == pytest.approx(0.2)

    def test_portfolio_with_risk_manager(self):
        risk_config = RiskConfig(max_positions=2)
        risk_manager = RiskManager(config=risk_config)
        portfolio = Portfolio(
            initial_cash=100000.0,
            risk_manager=risk_manager,
        )

        # 第一个仓位
        result1 = portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
        )
        assert result1.success

        # 第二个仓位
        result2 = portfolio.open_position(
            code="000002",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
        )
        assert result2.success

        # 第三个仓位应该被拒绝
        result3 = portfolio.open_position(
            code="000003",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
        )
        assert not result3.success
        assert result3.status == TradeStatus.FAILED
