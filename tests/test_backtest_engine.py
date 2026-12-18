"""
回测引擎测试
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.backtest import (
    BacktestEngine,
    BacktestConfig,
    BacktestResult,
    BacktestMetrics,
)
from mytrading.stoploss import TickStopLoss, TrailingStopLoss
from mytrading.strategies import BBIKDJStrategy, InstAccumulationStrategy, StrategyBase
from conftest import make_kline_df, make_inst_accumulation_df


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

        # next-open 成交：T 日 select 在 T+1 日 open 买入；fixture 留出涨幅让放飞激活+触发
        dates = pd.date_range("2024-01-01", periods=7, freq="D")
        closes = [10.0, 10.0, 11.5, 11.4, 10.7, 10.5, 10.5]
        highs = [10.1, 10.1, 11.6, 11.5, 10.8, 10.6, 10.6]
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
        result = engine.run(ProfitRunnerStrategy(), data, "2024-01-01", "2024-01-07")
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
        assert result.trades[0].reason_key == "strategy_trim_signal"
        assert result.trades[0].decision_layer == "strategy"
        assert result.trades[1].reason_key == "strategy_sell_signal"
        assert result.trades[0].shares < result.trades[1].shares

    def test_next_open_blocks_sell_decision_on_buy_day(self):
        class ImmediateExitStrategy(StrategyBase):
            name = "immediate_exit"

            def _validate_params(self) -> None:
                return None

            def _passes_filters(self, hist: pd.DataFrame) -> bool:
                return False

            def select(self, day: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
                return ["000001"] if str(pd.Timestamp(day).date()) == "2024-01-01" else []

            def get_stop_loss(self):
                return TickStopLoss(tick_buffer=0.05, use_close=True)

            def get_profit_runner(self):
                return None

            def get_sell_signal(self, position, current_bar, history):
                return True, "买入后首个可交易日退出"

        dates = pd.date_range("2024-01-01", periods=5, freq="D")
        df = pd.DataFrame({
            "date": dates,
            "open": [10.0, 11.0, 12.0, 13.0, 14.0],
            "high": [10.2, 11.2, 12.2, 13.2, 14.2],
            "low": [9.8, 10.8, 11.8, 12.8, 13.8],
            "close": [10.1, 11.1, 12.1, 13.1, 14.1],
            "volume": [1000.0] * 5,
        })

        engine = BacktestEngine(
            BacktestConfig(initial_capital=100_000, max_positions=1, position_size=0.5)
        )
        result = engine.run(ImmediateExitStrategy(), {"000001": df}, "2024-01-01", "2024-01-05")

        assert result.trades[0].buy_date == date(2024, 1, 2)
        assert result.trades[0].sell_decision_date == "2024-01-03"
        assert result.trades[0].sell_date == date(2024, 1, 4)
        assert result.trades[0].buy_signal_date == "2024-01-01"
        assert result.trades[0].initial_stop_price == 10.75

    def test_engine_persists_factor_hits_and_lifecycle_state(self):
        class LifecycleStrategy(StrategyBase):
            name = "lifecycle_backtest"

            def _validate_params(self) -> None:
                return None

            def _passes_filters(self, hist: pd.DataFrame) -> bool:
                return False

            def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
                return ["000001"] if str(pd.Timestamp(date).date()) == "2024-01-01" else []

            def get_stop_loss(self):
                return None

            def get_profit_runner(self):
                return None

            def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
                return ["B2_CONFIRMATION", "VOLUME_CONFIRM"]

            def get_factor_snapshots(self, hist: pd.DataFrame) -> dict:
                return {"mock": {"passed": True}}

            def get_entry_context(self, hist: pd.DataFrame) -> dict:
                return {
                    "entry_low": float(hist["low"].iloc[-1]),
                    "signal_family": "B2",
                    "use_zhixing_lifecycle": True,
                    "patience_days": 2,
                    "no_rise_action": "trim",
                    "no_rise_trim_ratio": 0.5,
                }

        # next-open + slippage 让 buy_price≈10.01。fixture 需让所有买后 close 都 ≥ buy_price
        # 以避免 ptl 抢在 no_rise 之前触发；T4 holding=2 时 no_rise 触发，T5 open 成交。
        dates = pd.date_range("2024-01-01", periods=5, freq="D")
        df = pd.DataFrame({
            "date": dates,
            "open": [10.0, 10.0, 10.0, 10.0, 10.0],
            "high": [10.05, 10.05, 10.06, 10.04, 10.05],
            "low": [9.96, 9.96, 9.97, 9.97, 9.96],
            "close": [10.0, 10.02, 10.05, 10.02, 10.02],
            "volume": [1000.0] * 5,
        })
        data = {"000001": df}

        engine = BacktestEngine(
            BacktestConfig(initial_capital=100_000, max_positions=1, position_size=1.0, holding_days=30)
        )
        result = engine.run(LifecycleStrategy(), data, "2024-01-01", "2024-01-05")

        assert result.trades[0].reason_key == "no_rise_trim"
        assert result.trades[0].decision_layer == "yellow"
        assert result.trades[0].signal_family == "B2"
        assert result.trades[0].factor_hits == ["B2_CONFIRMATION", "VOLUME_CONFIRM"]
        assert result.trades[0].lifecycle_state["signal_family"] == "B2"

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

    def test_pending_sell_is_kept_when_next_open_is_limit_down(self):
        class LimitDownExitStrategy(StrategyBase):
            name = "limit_down_exit"

            def _validate_params(self) -> None:
                return None

            def _passes_filters(self, hist: pd.DataFrame) -> bool:
                return False

            def select(self, day: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
                return ["000001"] if str(pd.Timestamp(day).date()) == "2024-01-01" else []

            def get_stop_loss(self):
                return None

            def get_profit_runner(self):
                return None

            def get_sell_signal(self, position, current_bar, history):
                return True, "S1 测试卖出"

        dates = pd.date_range("2024-01-01", periods=6, freq="D")
        frame = pd.DataFrame(
            {
                "date": dates,
                "open": [10.0, 10.0, 9.5, 8.55, 9.3, 9.2],
                "high": [10.2, 10.2, 9.7, 9.5, 9.5, 9.4],
                "low": [9.8, 9.8, 9.3, 8.5, 9.1, 9.0],
                "close": [10.0, 10.0, 9.5, 9.4, 9.3, 9.2],
                "volume": [1000.0] * 6,
            }
        )

        result = BacktestEngine(
            BacktestConfig(initial_capital=100_000, max_positions=1, position_size=0.5)
        ).run(LimitDownExitStrategy(), {"000001": frame}, "2024-01-01", "2024-01-06")

        assert result.trades
        assert result.trades[0].sell_date == date(2024, 1, 5)
