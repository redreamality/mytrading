"""
回测模块测试
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd
import pytest
from pathlib import Path

from mytrading.backtest import (
    BacktestEngine,
    BacktestConfig,
    BacktestResult,
    BacktestMetrics,
    compute_metrics,
    calculate_total_return,
    calculate_annualized_return,
    calculate_win_rate,
    calculate_max_drawdown,
    calculate_sharpe_ratio,
    generate_json_report,
    generate_html_report,
)
from mytrading.strategies import BBIKDJStrategy


def make_kline_df(n: int = 150, seed: int = 42) -> pd.DataFrame:
    """生成模拟 K 线数据"""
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


class TestBacktestEngine:
    def test_engine_initialization(self):
        config = BacktestConfig()
        engine = BacktestEngine(config)
        assert engine.config == config

    def test_engine_default_config(self):
        engine = BacktestEngine()
        assert engine.config.initial_capital == 100_000

    def test_engine_run_returns_result(self):
        strategy = BBIKDJStrategy()
        config = BacktestConfig(initial_capital=100_000)
        engine = BacktestEngine(config)

        # 准备测试数据
        data = {
            "000001": make_kline_df(150, seed=1),
            "000002": make_kline_df(150, seed=2),
        }
        # 使用字符串日期
        start = "2024-03-01"
        end = "2024-05-01"

        result = engine.run(strategy, data, start, end)
        assert isinstance(result, BacktestResult)
        assert result.strategy_name == "bbi_kdj"
        assert isinstance(result.trades, list)
        assert isinstance(result.metrics, BacktestMetrics)


class TestReportGeneration:
    def test_generate_json_report(self, tmp_path: Path):
        metrics = BacktestMetrics(
            total_return=0.1,
            annualized_return=0.4,
            win_rate=0.6,
            max_drawdown=0.05,
            sharpe_ratio=1.5,
            profit_factor=2.0,
            total_trades=10,
            winning_trades=6,
            losing_trades=4,
            avg_return_per_trade=0.02,
            avg_holding_days=5.0,
        )
        output_path = tmp_path / "report.json"
        generate_json_report(
            metrics=metrics,
            strategy_name="test",
            start_date="2024-01-01",
            end_date="2024-03-01",
            trades=[],
            output_path=output_path,
        )
        assert output_path.exists()

        with open(output_path) as f:
            data = json.load(f)
        assert data["strategy"] == "test"
        assert data["metrics"]["total_return"] == 0.1

    def test_generate_html_report(self, tmp_path: Path):
        metrics = BacktestMetrics(
            total_return=0.1,
            annualized_return=0.4,
            win_rate=0.6,
            max_drawdown=0.05,
            sharpe_ratio=1.5,
            profit_factor=2.0,
            total_trades=10,
            winning_trades=6,
            losing_trades=4,
            avg_return_per_trade=0.02,
            avg_holding_days=5.0,
        )
        output_path = tmp_path / "report.html"
        generate_html_report(
            metrics=metrics,
            strategy_name="test",
            start_date="2024-01-01",
            end_date="2024-03-01",
            trades=[],
            equity_curve=[("2024-01-01", 100_000), ("2024-02-01", 105_000)],
            output_path=output_path,
        )
        assert output_path.exists()

        content = output_path.read_text()
        assert "test" in content
