from __future__ import annotations

import pandas as pd
import pytest

from mytrading.factors import build_fill_pit_retest_snapshot, score_fill_pit_retest
from mytrading.config import load_strategies_config
from mytrading.strategies import BBIKDJStrategy, PeakKDJStrategy


def test_fill_pit_retest_factor_detects_old_peak_retest() -> None:
    frame = _fill_pit_frame()

    snapshot = build_fill_pit_retest_snapshot(frame, j_threshold=200, max_window=30)

    assert snapshot.passed is True
    assert snapshot.structure_ok is True
    assert snapshot.price_near_target is True
    assert snapshot.target_peak_close == 15.0
    assert snapshot.latest_peak_oc_max == 18.0
    assert snapshot.pit_depth_pct > 0.3
    assert score_fill_pit_retest(snapshot) > 0


def test_peak_kdj_strategy_uses_fill_pit_factor() -> None:
    strategy = PeakKDJStrategy(j_threshold=200, max_window=30)
    frame = _fill_pit_frame()

    assert strategy.select_single(frame) is True
    assert strategy.get_factor_hits(frame) == ["FILL_PIT_RETEST"]
    assert strategy.get_factor_snapshots(frame)["fill_pit_retest"]["passed"] is True


def test_peak_kdj_is_default_disabled_but_explicitly_available() -> None:
    assert load_strategies_config()["peak_kdj"]["enabled"] is False
    assert PeakKDJStrategy().name == "peak_kdj"


def test_bbi_kdj_uses_fill_pit_as_bounded_score_bonus(monkeypatch) -> None:
    strategy = BBIKDJStrategy()
    frame = _fill_pit_frame()
    monkeypatch.setattr(
        "mytrading.strategies.bbi_kdj_metadata.score_fill_pit_retest_signal",
        lambda hist: 40.0,
    )
    scored = strategy.get_signal_score(frame)
    monkeypatch.setattr(
        "mytrading.strategies.bbi_kdj_metadata.score_fill_pit_retest_signal",
        lambda hist: 0.0,
    )

    assert scored == pytest.approx(strategy.get_signal_score(frame) + 2.0)


def _fill_pit_frame() -> pd.DataFrame:
    close = [
        10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 14.0, 13.0, 12.0, 11.0,
        10.0, 10.5, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0,
        17.0, 16.0, 15.2, 14.8, 15.1,
    ]
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=len(close)),
            "open": close,
            "high": [value + 0.2 for value in close],
            "low": [value - 0.2 for value in close],
            "close": close,
            "volume": [1000.0] * len(close),
        }
    )
