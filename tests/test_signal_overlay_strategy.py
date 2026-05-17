from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.config import get_enabled_strategies
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.signal_overlay import SignalOverlayStrategy


class TableStrategy(StrategyBase):
    def __init__(self, name: str, table: dict[str, list[date]]) -> None:
        self.name = name
        self.description = name
        self.table = table
        super().__init__(name=name)

    def _validate_params(self) -> None:
        return None

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if hist.empty:
            return False
        day = pd.Timestamp(hist["date"].iloc[-1]).date()
        return day in self.table.get("AAA", [])

    def precompute_signals(self, data, trading_days):
        return self.table

    def get_stop_loss(self):
        return None

    def get_profit_runner(self):
        return None


def test_signal_overlay_filters_same_day_confirmations() -> None:
    d1, d2 = date(2024, 1, 2), date(2024, 1, 3)
    base = TableStrategy("base", {"AAA": [d1, d2], "BBB": [d2]})
    confirm = TableStrategy("big_bullish", {"AAA": [d1], "BBB": [d1]})

    strategy = SignalOverlayStrategy(base, [confirm])

    assert strategy.precompute_signals({}, [d1, d2]) == {"AAA": [d1]}


def test_signal_overlay_supports_recent_confirmation_lookback() -> None:
    d1, d2 = date(2024, 1, 2), date(2024, 1, 3)
    base = TableStrategy("base", {"AAA": [d2]})
    confirm = TableStrategy("big_bullish", {"AAA": [d1]})

    strategy = SignalOverlayStrategy(base, [confirm], lookback_days=1)

    assert strategy.precompute_signals({}, [d1, d2]) == {"AAA": [d2]}


def test_backtest_engine_consumes_overlay_strategy_precompute() -> None:
    days = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"])
    data = {
        "AAA": pd.DataFrame({
            "date": days, "open": [10.0, 10.0, 11.0], "high": [10.5, 11.5, 11.5],
            "low": [9.5, 9.8, 10.8], "close": [10.0, 11.0, 11.2], "volume": [100, 120, 130],
        })
    }
    base = TableStrategy("base", {"AAA": [date(2024, 1, 2)]})
    confirm = TableStrategy("big_bullish", {"AAA": [date(2024, 1, 2)]})
    strategy = SignalOverlayStrategy(base, [confirm])

    result = BacktestEngine(BacktestConfig(max_positions=1, position_size=1.0)).run(
        strategy, data, "2024-01-02", "2024-01-04"
    )

    assert result.strategy_name == "base_with_big_bullish"
    assert result.metrics.total_trades == 1
    assert result.trades[0].factor_hits == ["CONFIRMED_BY_BIG_BULLISH"]


def test_confirmation_strategies_are_not_default_standalone_entries() -> None:
    enabled = get_enabled_strategies()

    assert "breakout_volume" not in enabled
    assert "big_bullish" not in enabled
