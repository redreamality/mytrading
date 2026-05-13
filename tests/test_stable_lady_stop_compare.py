from __future__ import annotations

from argparse import Namespace
from datetime import date
from pathlib import Path
import sys
from types import SimpleNamespace

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts" / "research"
sys.path.insert(0, str(SCRIPT_DIR))

import compare_stable_lady_stop_methods as compare


class FakeStopVariantStrategy:
    precompute_calls = 0
    signal_tables = []

    def __init__(self, variant: str, *, signal_table=None, **_params) -> None:
        self.variant = variant
        self.name = f"fake_{variant}"
        self.signal_table = signal_table
        self.signal_tables.append(signal_table)

    def precompute_signals(self, _data, _days):
        type(self).precompute_calls += 1
        return {"000001": [date(2024, 1, 1)]}


class FakeBacktestEngine:
    seen_signal_tables = []

    def __init__(self, _config) -> None:
        return None

    def run(self, strategy, _data, _start, _end, *, trading_days, signal_index):
        self.seen_signal_tables.append(strategy.signal_table)
        assert trading_days == [date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 3)]
        assert signal_index == {date(2024, 1, 1): ["000001"]}
        metrics = SimpleNamespace(
            total_return=0.0,
            annualized_return=0.0,
            win_rate=0.0,
            max_drawdown=0.0,
            sharpe_ratio=0.0,
            profit_factor=0.0,
            total_trades=0,
            avg_holding_days=0.0,
        )
        return SimpleNamespace(metrics=metrics, trades=[])


def test_compare_reuses_signal_table_across_variants(monkeypatch, tmp_path) -> None:
    FakeStopVariantStrategy.precompute_calls = 0
    FakeStopVariantStrategy.signal_tables = []
    FakeBacktestEngine.seen_signal_tables = []
    data = {"000001": _frame()}

    monkeypatch.setattr(compare, "VARIANTS", ("first", "second"))
    monkeypatch.setattr(compare, "VARIANT_DESCRIPTIONS", {})
    monkeypatch.setattr(compare, "StopVariantStrategy", FakeStopVariantStrategy)
    monkeypatch.setattr(compare, "BacktestEngine", FakeBacktestEngine)
    monkeypatch.setattr(compare, "load_kline_data", lambda *_args, **_kwargs: data)
    monkeypatch.setattr(compare, "load_strategies_config", lambda: {"bbi_kdj": {"params": {}}})
    monkeypatch.setattr(
        compare,
        "parse_args",
        lambda: Namespace(
            start="2024-01-01",
            end="2024-01-03",
            output=str(tmp_path),
            data_root="data",
            limit=0,
        ),
    )

    assert compare.main() == 0

    expected = {"000001": [date(2024, 1, 1)]}
    assert FakeStopVariantStrategy.precompute_calls == 1
    assert FakeBacktestEngine.seen_signal_tables == [expected, expected]


def _frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=3, freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": [10.0, 10.1, 10.2],
        "high": [10.2, 10.3, 10.4],
        "low": [9.9, 10.0, 10.1],
        "close": [10.0, 10.1, 10.2],
        "volume": [1000.0, 1000.0, 1000.0],
    })
