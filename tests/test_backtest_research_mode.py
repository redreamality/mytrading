from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.strategies import StrategyBase


class ThreeSignalStrategy(StrategyBase):
    name = "three_signal"

    def _validate_params(self) -> None:
        return None

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return False

    def select(self, day: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        if str(pd.Timestamp(day).date()) == "2024-01-01":
            return ["000001", "000002", "000003"]
        return []

    def get_stop_loss(self):
        return None

    def get_profit_runner(self):
        return None


def _flat_data() -> dict[str, pd.DataFrame]:
    dates = pd.date_range("2024-01-01", periods=3, freq="D")
    frame = pd.DataFrame({
        "date": dates,
        "open": [10.0, 10.0, 10.0],
        "high": [10.2, 10.2, 10.2],
        "low": [9.8, 9.8, 9.8],
        "close": [10.0, 10.0, 10.0],
        "volume": [1000.0, 1000.0, 1000.0],
    })
    return {code: frame.copy() for code in ["000001", "000002", "000003"]}


def test_research_signal_mode_buys_all_same_day_signals() -> None:
    config = BacktestConfig(
        initial_capital=20_000,
        max_positions=1,
        position_size=0.5,
        research_signal_mode=True,
    )
    result = BacktestEngine(config).run(
        ThreeSignalStrategy(),
        _flat_data(),
        "2024-01-01",
        "2024-01-03",
    )

    assert {trade.code for trade in result.trades} == {"000001", "000002", "000003"}
    assert all(trade.buy_signal_date == "2024-01-01" for trade in result.trades)
    assert min(record.cash for record in result.daily_records) < 0


def test_default_backtest_keeps_position_limit() -> None:
    config = BacktestConfig(initial_capital=20_000, max_positions=1, position_size=0.5)
    result = BacktestEngine(config).run(
        ThreeSignalStrategy(),
        _flat_data(),
        "2024-01-01",
        "2024-01-03",
    )

    assert len({trade.code for trade in result.trades}) == 1


def test_engine_uses_supplied_signal_index_without_precompute() -> None:
    class IndexedStrategy(ThreeSignalStrategy):
        def precompute_signals(self, _data, _days):
            raise AssertionError("signal_index should bypass strategy precompute")

        def select(self, _day: pd.Timestamp, _data: dict[str, pd.DataFrame]) -> list[str]:
            return []

    result = BacktestEngine(BacktestConfig(initial_capital=20_000)).run(
        IndexedStrategy(),
        _flat_data(),
        "2024-01-01",
        "2024-01-03",
        trading_days=[date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 3)],
        signal_index={date(2024, 1, 1): ["000001"]},
    )

    assert [trade.code for trade in result.trades] == ["000001"]


def test_engine_ranks_candidates_by_remaining_capacity() -> None:
    class RankedStrategy(ThreeSignalStrategy):
        def select(self, day: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
            current = str(pd.Timestamp(day).date())
            if current == "2024-01-01":
                return ["000001"]
            if current == "2024-01-02":
                return ["000002", "000003"]
            return []

        def get_signal_score(self, hist: pd.DataFrame) -> float:
            return float(hist.iloc[-1]["close"])

    data = _flat_data()
    data["000002"]["close"] = [10.0, 10.0, 10.0]
    data["000003"]["close"] = [20.0, 20.0, 20.0]

    result = BacktestEngine(BacktestConfig(max_positions=2, position_size=0.2)).run(
        RankedStrategy(),
        data,
        "2024-01-01",
        "2024-01-04",
    )

    assert {trade.code for trade in result.trades} == {"000001", "000003"}
