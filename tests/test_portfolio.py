"""
Portfolio 模块测试
"""
from __future__ import annotations

from datetime import date

import pytest

from mytrading.portfolio import (
    Portfolio,
    Holding,
    ClosedTrade,
    PortfolioSnapshot,
    RiskConfig,
    RiskManager,
    RiskCheckStatus,
    OpenResult,
    CloseResult,
    TradeStatus,
)
from mytrading.backtest.costs import CostCalculator, TradingCosts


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


class TestPortfolioIntegration:
    """Portfolio 与 BacktestEngine 集成测试"""

    def test_backtest_engine_has_portfolio(self):
        from mytrading.backtest import BacktestEngine, BacktestConfig

        config = BacktestConfig(initial_capital=100000.0)
        engine = BacktestEngine(config)

        assert hasattr(engine, "portfolio")
        assert isinstance(engine.portfolio, Portfolio)
        assert engine.portfolio.cash == 100000.0

    def test_backtest_result_has_daily_records(self):
        """测试回测结果包含每日记录"""
        import numpy as np
        import pandas as pd
        from mytrading.backtest import BacktestEngine, BacktestConfig
        from mytrading.strategies import BBIKDJStrategy

        # 生成测试数据
        def make_kline_df(n: int = 150, seed: int = 42) -> pd.DataFrame:
            rng = np.random.default_rng(seed)
            close = 100 + np.cumsum(rng.normal(0, 1, n))
            high = close + rng.uniform(0.5, 2, n)
            low = close - rng.uniform(0.5, 2, n)
            open_ = close + rng.uniform(-1, 1, n)
            volume = rng.integers(1000, 10000, n).astype(float)
            dates = pd.date_range("2024-01-01", periods=n, freq="D")
            return pd.DataFrame({
                "date": dates,
                "open": open_,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume,
            })

        strategy = BBIKDJStrategy()
        config = BacktestConfig(initial_capital=100000.0)
        engine = BacktestEngine(config)

        data = {
            "000001": make_kline_df(150, seed=1),
            "000002": make_kline_df(150, seed=2),
        }

        result = engine.run(strategy, data, "2024-03-01", "2024-05-01")

        # 验证 daily_records 存在且不为空
        assert hasattr(result, "daily_records")
        assert len(result.daily_records) > 0

        # 验证每日记录结构
        first_record = result.daily_records[0]
        assert hasattr(first_record, "date")
        assert hasattr(first_record, "cash")
        assert hasattr(first_record, "equity")
        assert hasattr(first_record, "position_ratio")
        assert hasattr(first_record, "holdings")
        assert hasattr(first_record, "trades_today")

        # 验证 DataFrame 方法
        daily_summary = result.get_daily_summary()
        assert isinstance(daily_summary, pd.DataFrame)
        assert "date" in daily_summary.columns
        assert "equity" in daily_summary.columns
        assert "position_ratio" in daily_summary.columns

        all_trades = result.get_all_trades()
        assert isinstance(all_trades, pd.DataFrame)
