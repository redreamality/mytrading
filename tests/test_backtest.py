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
from mytrading.stoploss import TrailingStopLoss
from mytrading.strategies import BBIKDJStrategy, InstAccumulationStrategy, StrategyBase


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


def make_inst_accumulation_df(n: int = 220) -> pd.DataFrame:
    """构造一个可触发 InstAccumulationStrategy 信号的数据集。"""
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    close: list[float] = []
    price = 100.0
    for i in range(n):
        if i < 140:
            price += 0.25
        elif i < 165:
            price += 0.35
        elif i < 175:
            price -= 0.70
        elif i == 175:
            price += 1.40
        else:
            price += 0.20
        close.append(round(price, 2))

    open_ = [round(c - 0.20, 2) for c in close]
    open_[175] = round(close[175] - 1.00, 2)  # 明确阳线反包
    high = [round(max(o, c) + 0.40, 2) for o, c in zip(open_, close)]
    low = [round(min(o, c) - 0.40, 2) for o, c in zip(open_, close)]
    volume = [float(10_000 + (i % 5) * 200) for i in range(n)]
    for i in range(90, 95):
        volume[i] = 32_000.0  # 周线倍量代理
    volume[175] = 30_000.0  # B1 当天量能放大

    return pd.DataFrame(
        {
            "date": dates,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        }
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

    def test_engine_supports_strategy_sell_signal(self):
        class SignalExitStrategy(StrategyBase):
            name = "signal_exit"

            def _validate_params(self) -> None:
                return None

            def _passes_filters(self, hist: pd.DataFrame) -> bool:
                return True

            def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
                return ["000001"]

            def get_stop_loss(self):
                return None

            def get_profit_runner(self):
                return None

            def get_sell_signal(self, position, current_bar, history):
                if len(history) >= 3 and float(current_bar["close"]) < 10.5:
                    return True, "策略卖出: 测试信号"
                return False, ""

        dates = pd.date_range("2024-01-01", periods=6, freq="D")
        closes = [10.0, 10.8, 10.4, 10.3, 10.2, 10.1]
        df = pd.DataFrame({
            "date": dates,
            "open": closes,
            "high": [c + 0.2 for c in closes],
            "low": [c - 0.2 for c in closes],
            "close": closes,
            "volume": [10000.0] * len(closes),
        })
        data = {"000001": df}

        engine = BacktestEngine(BacktestConfig(initial_capital=100_000, holding_days=30))
        result = engine.run(SignalExitStrategy(), data, "2024-01-01", "2024-01-06")
        assert any("策略卖出" in t.exit_reason for t in result.trades)

    def test_engine_supports_profit_runner(self):
        class ProfitRunnerStrategy(StrategyBase):
            name = "profit_runner"

            def _validate_params(self) -> None:
                return None

            def _passes_filters(self, hist: pd.DataFrame) -> bool:
                return True

            def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
                target = pd.Timestamp("2024-01-01")
                return ["000001"] if pd.Timestamp(date) == target else []

            def get_stop_loss(self):
                return None

            def get_profit_runner(self):
                return TrailingStopLoss(activate_profit=0.05, pullback_pct=0.03, use_close=True)

        dates = pd.date_range("2024-01-01", periods=6, freq="D")
        closes = [10.0, 10.9, 10.8, 10.4, 10.3, 10.2]
        highs = [10.1, 11.0, 10.9, 10.5, 10.4, 10.3]
        df = pd.DataFrame({
            "date": dates,
            "open": closes,
            "high": highs,
            "low": [c - 0.2 for c in closes],
            "close": closes,
            "volume": [12000.0] * len(closes),
        })
        data = {"000001": df}

        engine = BacktestEngine(BacktestConfig(initial_capital=100_000, holding_days=30))
        result = engine.run(ProfitRunnerStrategy(), data, "2024-01-01", "2024-01-06")
        assert any("放飞止盈" in t.exit_reason for t in result.trades)

    def test_engine_supports_partial_sell_ratio(self):
        class PartialSellStrategy(StrategyBase):
            name = "partial_sell"

            def _validate_params(self) -> None:
                return None

            def _passes_filters(self, hist: pd.DataFrame) -> bool:
                return False

            def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
                # 仅首日开仓一次
                return ["000001"] if str(pd.Timestamp(date).date()) == "2024-01-01" else []

            def get_stop_loss(self):
                return None

            def get_profit_runner(self):
                return None

            def get_sell_signal(self, position, current_bar, history):
                d = str(pd.Timestamp(current_bar["date"]).date())
                if d == "2024-01-03" and not position.entry_context.get("half_done", False):
                    position.entry_context["half_done"] = True
                    return True, "减半测试", 0.5
                if d == "2024-01-05":
                    return True, "全平测试", 1.0
                return False, ""

        dates = pd.date_range("2024-01-01", periods=6, freq="D")
        closes = [10.0, 10.2, 10.4, 10.5, 10.3, 10.1]
        df = pd.DataFrame({
            "date": dates,
            "open": closes,
            "high": [c + 0.3 for c in closes],
            "low": [c - 0.3 for c in closes],
            "close": closes,
            "volume": [12000.0] * len(closes),
        })
        data = {"000001": df}

        engine = BacktestEngine(
            BacktestConfig(initial_capital=200_000, max_positions=1, position_size=1.0, holding_days=30)
        )
        result = engine.run(PartialSellStrategy(), data, "2024-01-01", "2024-01-06")

        assert len(result.trades) == 2
        assert "减半测试" in result.trades[0].exit_reason
        assert "全平测试" in result.trades[1].exit_reason
        assert result.trades[0].shares < result.trades[1].shares

    def test_engine_supports_string_date_column(self):
        class OneShotStrategy(StrategyBase):
            name = "oneshot"

            def _validate_params(self) -> None:
                return None

            def _passes_filters(self, hist: pd.DataFrame) -> bool:
                return False

            def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
                return ["000001"] if str(pd.Timestamp(date).date()) == "2024-01-02" else []

            def get_stop_loss(self):
                return None

            def get_profit_runner(self):
                return None

        df = make_kline_df(20, seed=123)
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")  # 模拟 CSV 字符串日期
        data = {"000001": df}

        engine = BacktestEngine(BacktestConfig(initial_capital=100_000, max_positions=1))
        result = engine.run(OneShotStrategy(), data, "2024-01-01", "2024-01-20")
        assert len(result.trades) >= 1

    def test_inst_accumulation_can_trade(self):
        strategy = InstAccumulationStrategy(
            weekly_spike_ratio=1.5,
            daily_pullback_pct=0.02,
            daily_volume_ratio=1.05,
            min_history_days=80,
        )
        df = make_inst_accumulation_df()
        data = {"000001": df}

        # 先验证某个日期能被选中
        picks = strategy.select(pd.Timestamp("2024-09-02"), data)
        assert "000001" in picks

        engine = BacktestEngine(BacktestConfig(initial_capital=100_000, max_positions=1))
        result = engine.run(strategy, data, "2024-01-01", "2024-11-01")
        assert len(result.trades) >= 1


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
