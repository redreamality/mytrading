from __future__ import annotations

from datetime import date
from pathlib import Path
import sys

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts" / "research"
sys.path.insert(0, str(SCRIPT_DIR))

import validate_stable_lady_stop_signals as validation
from stable_lady_stop_variants import OpponentPunchStopLoss


class FakeSignalStrategy:
    name = "fake_signal"

    def __init__(self, variant: str, **_params) -> None:
        self.variant = variant
        self.name = f"fake_{variant}"

    def precompute_signals(self, data, _days):
        return {code: [date(2024, 1, 1)] for code in data}

    def get_stop_loss(self):
        return None

    def get_entry_context(self, _hist):
        return {"use_zhixing_lifecycle": False}

    def get_factor_hits(self, _hist):
        return []

    def get_factor_snapshots(self, _hist):
        return {}

    def get_sell_signal(self, _position, current_bar, _history):
        current_date = pd.Timestamp(current_bar["date"]).date()
        if current_date == date(2024, 1, 3):
            return True, "测试退出"
        return False, ""


def test_signal_validation_walks_every_executable_signal(monkeypatch) -> None:
    monkeypatch.setattr(validation, "StopVariantStrategy", FakeSignalStrategy)
    monkeypatch.setattr(validation, "VARIANTS", ("fake",))
    data = {"000001": _frame(), "000002": _frame()}

    cases, trades, coverage = validation._run_window(
        "test", date(2024, 1, 1), date(2024, 1, 4), data, {}
    )

    assert coverage["signals"] == 2
    assert coverage["executable_signals"] == 2
    assert len(cases) == 2
    assert len(trades) == 2
    assert {row["code"] for row in cases} == {"000001", "000002"}


def test_opponent_punch_waits_for_quick_reclaim_then_exits_on_second_break() -> None:
    stop = OpponentPunchStopLoss()
    position = _position()
    frame = _opponent_frame([10.0] * 120 + [9.8, 10.2, 9.7])

    assert stop.should_exit(position, frame.iloc[120], frame.iloc[:121]) == (False, "")
    assert stop.should_exit(position, frame.iloc[121], frame.iloc[:122]) == (False, "")
    should_exit, reason = stop.should_exit(position, frame.iloc[122], frame.iloc[:123])

    assert should_exit is True
    assert "再次跌破黄线" in reason


def test_opponent_punch_exits_when_yellow_is_not_reclaimed_fast() -> None:
    stop = OpponentPunchStopLoss(reclaim_days=2)
    position = _position()
    frame = _opponent_frame([10.0] * 120 + [9.8, 9.85, 9.86, 9.87])

    assert stop.should_exit(position, frame.iloc[120], frame.iloc[:121]) == (False, "")
    assert stop.should_exit(position, frame.iloc[121], frame.iloc[:122]) == (False, "")
    assert stop.should_exit(position, frame.iloc[122], frame.iloc[:123]) == (False, "")
    should_exit, reason = stop.should_exit(position, frame.iloc[123], frame.iloc[:124])

    assert should_exit is True
    assert "未有效收回黄线" in reason


def _frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=4, freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": [10.0, 10.2, 10.4, 10.6],
        "high": [10.1, 10.3, 10.5, 10.7],
        "low": [9.9, 10.1, 10.3, 10.5],
        "close": [10.0, 10.2, 10.4, 10.6],
        "volume": [1000.0] * 4,
    })


def _opponent_frame(closes: list[float]) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": closes,
        "high": [value + 0.1 for value in closes],
        "low": [value - 0.1 for value in closes],
        "close": closes,
        "volume": [1000.0] * len(closes),
    })


def _position():
    return type("PositionLike", (), {"entry_context": {}})()
