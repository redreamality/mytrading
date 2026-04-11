"""
Holding / ClosedTrade 测试
"""
from __future__ import annotations

from datetime import date

import pytest

from mytrading.portfolio import Holding, ClosedTrade


class TestHolding:
    def test_holding_creation(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
        )
        assert holding.code == "000001"
        assert holding.buy_price == 10.0
        assert holding.shares == 1000
        assert holding.current_price == 10.0
        assert holding.highest_price == 10.0

    def test_holding_cost_basis(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
        )
        assert holding.cost_basis == 10000.0

    def test_holding_market_value(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            current_price=12.0,
        )
        assert holding.market_value == 12000.0

    def test_holding_unrealized_pnl(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            current_price=12.0,
        )
        assert holding.unrealized_pnl == 2000.0
        assert holding.unrealized_pnl_pct == pytest.approx(0.2)

    def test_holding_update_price(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
        )
        holding.update_price(12.0)
        assert holding.current_price == 12.0
        assert holding.highest_price == 12.0

        holding.update_price(11.0)
        assert holding.current_price == 11.0
        assert holding.highest_price == 12.0  # 最高价不变

    def test_holding_to_position_info(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            entry_context={"low": 9.5},
        )
        pos_info = holding.to_position_info()
        assert pos_info.code == "000001"
        assert pos_info.buy_price == 10.0
        assert pos_info.shares == 1000
        assert pos_info.entry_context == {"low": 9.5}


class TestClosedTrade:
    def test_closed_trade_creation(self):
        trade = ClosedTrade(
            code="000001",
            buy_date=date(2024, 1, 1),
            sell_date=date(2024, 1, 10),
            buy_price=10.0,
            sell_price=12.0,
            shares=1000,
            return_pct=0.2,
            holding_days=9,
            exit_reason="止盈",
        )
        assert trade.code == "000001"
        assert trade.return_pct == 0.2

    def test_closed_trade_gross_pnl(self):
        trade = ClosedTrade(
            code="000001",
            buy_date=date(2024, 1, 1),
            sell_date=date(2024, 1, 10),
            buy_price=10.0,
            sell_price=12.0,
            shares=1000,
            return_pct=0.2,
            holding_days=9,
            exit_reason="止盈",
        )
        assert trade.gross_pnl == 2000.0

    def test_closed_trade_net_pnl(self):
        trade = ClosedTrade(
            code="000001",
            buy_date=date(2024, 1, 1),
            sell_date=date(2024, 1, 10),
            buy_price=10.0,
            sell_price=12.0,
            shares=1000,
            return_pct=0.2,
            holding_days=9,
            exit_reason="止盈",
            buy_cost=10.0,
            sell_cost=15.0,
        )
        assert trade.total_cost == 25.0
        assert trade.net_pnl == 1975.0
