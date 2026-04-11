"""
回测配置与指标计算测试
"""
from __future__ import annotations

import pytest

from mytrading.backtest import (
    BacktestConfig,
    BacktestMetrics,
    compute_metrics,
    calculate_total_return,
    calculate_annualized_return,
    calculate_win_rate,
    calculate_max_drawdown,
    calculate_sharpe_ratio,
)


class TestBacktestConfig:
    def test_default_config(self):
        config = BacktestConfig()
        assert config.initial_capital == 100_000  # 实际默认值
        assert config.max_positions == 5
        assert config.position_size == 0.2

    def test_custom_config(self):
        config = BacktestConfig(
            initial_capital=500_000,
            max_positions=10,
            position_size=0.1,
        )
        assert config.initial_capital == 500_000
        assert config.max_positions == 10
        assert config.position_size == 0.1


class TestMetrics:
    def test_calculate_total_return(self):
        # 累乘收益率: (1+0.1)*(1+0.2) - 1 = 0.32
        returns = [0.1, 0.2]
        assert calculate_total_return(returns) == pytest.approx(0.32)

    def test_calculate_total_return_empty(self):
        assert calculate_total_return([]) == 0.0

    def test_calculate_win_rate(self):
        # 3 wins out of 5
        returns = [0.1, -0.05, 0.2, -0.1, 0.15]
        assert calculate_win_rate(returns) == pytest.approx(0.6)

    def test_calculate_win_rate_empty(self):
        assert calculate_win_rate([]) == 0.0

    def test_calculate_max_drawdown(self):
        # 100 -> 120 -> 90 -> 110
        # Max drawdown from 120 to 90 = 25%
        equity_curve = [100, 120, 90, 110]
        assert calculate_max_drawdown(equity_curve) == pytest.approx(0.25)

    def test_calculate_max_drawdown_no_drawdown(self):
        equity_curve = [100, 110, 120, 130]
        assert calculate_max_drawdown(equity_curve) == 0.0

    def test_calculate_sharpe_ratio(self):
        returns = [0.01, 0.02, -0.01, 0.03, 0.01]
        sharpe = calculate_sharpe_ratio(returns, risk_free_rate=0.0)
        assert isinstance(sharpe, float)

    def test_calculate_sharpe_ratio_empty(self):
        assert calculate_sharpe_ratio([]) == 0.0

    def test_compute_metrics(self):
        trade_returns = [0.1, -0.05, 0.15]
        holding_days = [5, 3, 7]
        equity_curve = [100000, 105000, 102000, 110000]
        total_days = 60

        metrics = compute_metrics(trade_returns, holding_days, equity_curve, total_days)
        assert isinstance(metrics, BacktestMetrics)
        assert metrics.total_trades == 3
        assert metrics.winning_trades == 2
        assert metrics.losing_trades == 1
