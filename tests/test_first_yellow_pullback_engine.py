from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.strategies import ZhixingFirstYellowPullbackStrategy


class _EngineYellowStopStrategy(ZhixingFirstYellowPullbackStrategy):
    name = "test_first_yellow_pullback_engine"

    def select(self, day, data):
        return ["000001"] if pd.Timestamp(day).date() == date(2024, 1, 1) else []

    def precompute_signals(self, data, trading_days):
        return None

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        return {
            "entry_low": float(hist["low"].iloc[-1]),
            "first_yellow_fly_done": False,
            "first_yellow_white_armed": False,
        }

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return []

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict:
        return {}


def test_engine_records_buy_bar_stop_and_sells_after_second_yellow_close() -> None:
    dates = pd.date_range("2024-01-01", periods=5, freq="D")
    closes = [10.1, 9.9, 9.8, 9.7, 9.6]
    frame = pd.DataFrame(
        {
            "date": dates,
            "open": [10.0, 10.0, 9.9, 9.7, 9.6],
            "high": [10.2, 10.1, 10.0, 9.9, 9.8],
            "low": [9.8, 9.6, 9.7, 9.6, 9.5],
            "close": closes,
            "volume": [1000.0] * 5,
            "amount": [10000.0] * 5,
            "zx_white": [10.2] * 5,
            "zx_yellow": [9.5, 10.0, 10.0, 10.0, 10.0],
        }
    )
    strategy = _EngineYellowStopStrategy(
        stop_anchor="buy_bar",
        stop_tick_buffer=0.05,
        yellow_exit_confirm_days=2,
        fly_trim_ratio=0.0,
    )
    result = BacktestEngine(
        BacktestConfig(initial_capital=100_000, max_positions=1, position_size=0.5)
    ).run(strategy, {"000001": frame}, "2024-01-01", "2024-01-05")

    trade = result.trades[0]
    assert trade.initial_stop_price == 9.55
    assert trade.sell_decision_date == "2024-01-03"
    assert trade.sell_date == date(2024, 1, 4)
    assert trade.reason_key == "strategy_stop_loss"
    assert "黄线止损" in trade.exit_reason
