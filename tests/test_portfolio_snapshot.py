"""
PortfolioSnapshot 测试
"""
from __future__ import annotations

from datetime import date

import pytest

from mytrading.portfolio import Holding, PortfolioSnapshot


class TestPortfolioSnapshot:
    def test_snapshot_creation(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            current_price=12.0,
        )
        snapshot = PortfolioSnapshot(
            date=date(2024, 1, 10),
            cash=50000.0,
            holdings={"000001": holding},
        )
        assert snapshot.date == date(2024, 1, 10)
        assert snapshot.cash == 50000.0
        assert snapshot.position_count == 1

    def test_snapshot_total_equity(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            current_price=12.0,
        )
        snapshot = PortfolioSnapshot(
            date=date(2024, 1, 10),
            cash=50000.0,
            holdings={"000001": holding},
        )
        assert snapshot.total_market_value == 12000.0
        assert snapshot.total_equity == 62000.0

    def test_snapshot_position_weight(self):
        holding = Holding(
            code="000001",
            buy_date=date(2024, 1, 1),
            buy_price=10.0,
            shares=1000,
            current_price=10.0,
        )
        snapshot = PortfolioSnapshot(
            date=date(2024, 1, 10),
            cash=90000.0,
            holdings={"000001": holding},
        )
        # 10000 / 100000 = 0.1
        assert snapshot.get_position_weight("000001") == pytest.approx(0.1)
        assert snapshot.get_position_weight("000002") == 0.0
