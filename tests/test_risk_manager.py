"""
RiskManager 测试
"""
from __future__ import annotations

from datetime import date

from mytrading.portfolio import (
    Portfolio,
    RiskConfig,
    RiskManager,
    RiskCheckStatus,
)


class TestRiskManager:
    def test_risk_config_defaults(self):
        config = RiskConfig()
        assert config.max_positions == 5
        assert config.max_position_weight == 0.25
        assert config.max_total_position == 0.8

    def test_risk_manager_check_can_open_ok(self):
        portfolio = Portfolio(initial_cash=100000.0)
        risk_manager = RiskManager(config=RiskConfig())

        result = risk_manager.check_can_open(
            portfolio=portfolio,
            code="000001",
            price=10.0,
            shares=1000,
        )
        assert result.can_trade
        assert result.status == RiskCheckStatus.OK

    def test_risk_manager_reject_duplicate(self):
        portfolio = Portfolio(initial_cash=100000.0)
        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )
        risk_manager = RiskManager(config=RiskConfig())

        result = risk_manager.check_can_open(
            portfolio=portfolio,
            code="000001",
            price=10.0,
            shares=1000,
        )
        assert not result.can_trade
        assert result.status == RiskCheckStatus.REJECTED
        assert "已持有" in result.message

    def test_risk_manager_reject_max_positions(self):
        config = RiskConfig(max_positions=2)
        portfolio = Portfolio(initial_cash=100000.0)
        # 开两个仓位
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
            buy_price=10.0,
            shares=1000,
            skip_risk_check=True,
        )
        risk_manager = RiskManager(config=config)

        result = risk_manager.check_can_open(
            portfolio=portfolio,
            code="000003",
            price=10.0,
            shares=1000,
        )
        assert not result.can_trade
        assert "上限" in result.message

    def test_risk_manager_portfolio_stop_loss(self):
        portfolio = Portfolio(initial_cash=100000.0)
        # 模拟亏损
        portfolio.open_position(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=5000,
            skip_risk_check=True,
        )
        # 更新价格使回撤超过 15%
        portfolio.update_prices({"000001": 6.0})

        config = RiskConfig(portfolio_stop_loss=0.15)
        risk_manager = RiskManager(config=config)

        triggered, reason = risk_manager.check_portfolio_stop_loss(portfolio)
        assert triggered
        assert "回撤" in reason
