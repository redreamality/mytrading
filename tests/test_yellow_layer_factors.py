from __future__ import annotations

from datetime import date

import pandas as pd

from conftest import make_position
from mytrading.factors import (
    evaluate_drip_exit,
    evaluate_line_defense,
    evaluate_no_rise,
    evaluate_post_profit_round_trip,
    evaluate_profit_turn_loss,
    evaluate_release_profit,
    evaluate_s1_exit,
    update_punch_through_state,
)


def test_evaluate_no_rise_detects_cost_zone_stall() -> None:
    position = make_position(buy_date=date(2024, 1, 2), buy_price=10.0)
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=4, freq="D"),
            "open": [10.0, 10.0, 10.0, 10.0],
            "high": [10.05, 10.06, 10.04, 10.05],
            "low": [9.96, 9.95, 9.97, 9.96],
            "close": [10.00, 10.04, 9.98, 10.02],
            "volume": [1000.0] * 4,
        }
    )

    snapshot = evaluate_no_rise(position, history, patience_days=2, cost_band_pct=0.01)

    assert snapshot.triggered is True
    assert snapshot.holding_days == 3


def test_evaluate_profit_turn_loss_detects_round_trip() -> None:
    position = make_position(buy_date=date(2024, 1, 2), buy_price=10.0)
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=3, freq="D"),
            "open": [10.0, 10.4, 9.8],
            "high": [10.1, 10.8, 9.9],
            "low": [9.9, 10.2, 9.5],
            "close": [10.0, 10.5, 9.8],
            "volume": [1000.0] * 3,
        }
    )

    snapshot = evaluate_profit_turn_loss(position, history.iloc[-1], history)

    assert snapshot.triggered is True
    assert snapshot.peak_return_pct > 0
    assert snapshot.current_return_pct < 0


def test_evaluate_profit_turn_loss_ignores_intraday_only_profit() -> None:
    position = make_position(buy_date=date(2024, 1, 2), buy_price=10.0)
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=2, freq="D"),
            "open": [10.0, 9.8],
            "high": [10.4, 10.2],
            "low": [9.7, 9.6],
            "close": [9.9, 9.8],
            "volume": [1000.0, 1000.0],
        }
    )

    snapshot = evaluate_profit_turn_loss(position, history.iloc[-1], history)

    assert snapshot.triggered is False
    assert snapshot.peak_return_pct < 0


def test_post_profit_round_trip_waits_until_profit_was_released() -> None:
    position = make_position(buy_date=date(2024, 1, 2), buy_price=10.0)
    current = pd.Series({"date": date(2024, 1, 4), "close": 10.0})

    without_release = evaluate_post_profit_round_trip(position, current, {})
    after_release = evaluate_post_profit_round_trip(position, current, {"release_profit_done": True})

    assert without_release.triggered is False
    assert after_release.triggered is True
    assert after_release.current_return_pct == 0


def test_line_defense_and_punch_through_threshold() -> None:
    history = _make_yellow_break_frame()

    line_snapshot = evaluate_line_defense(history)
    entry_context, punch_snapshot = update_punch_through_state({}, history)

    assert line_snapshot is not None
    assert line_snapshot.close_below_yellow is True
    assert punch_snapshot.started_today is True
    assert entry_context["yellow_punch_through_threshold"] == history["low"].iloc[-1]


def test_release_profit_detects_pullback_after_peak() -> None:
    position = make_position(buy_date=date(2024, 1, 2), buy_price=10.0)
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=4, freq="D"),
            "open": [10.0, 10.6, 10.8, 10.7],
            "high": [10.1, 10.9, 11.1, 10.8],
            "low": [9.9, 10.5, 10.7, 10.4],
            "close": [10.0, 10.8, 11.0, 10.6],
            "volume": [1000.0] * 4,
        }
    )

    snapshot = evaluate_release_profit(position, history, activate_profit=0.05, pullback_pct=0.03)

    assert snapshot.triggered is True
    assert snapshot.peak_price > 10.5


def test_s1_exit_wraps_stoploss_logic() -> None:
    position = make_position(buy_date=date(2024, 1, 2), buy_price=10.0)
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=7, freq="D"),
            "open": [10.0, 10.2, 10.4, 10.6, 10.8, 11.0, 11.2],
            "high": [10.2, 10.4, 10.6, 10.8, 11.0, 11.3, 11.3],
            "low": [9.9, 10.1, 10.3, 10.5, 10.7, 10.8, 10.4],
            "close": [10.1, 10.3, 10.5, 10.7, 10.9, 11.1, 10.7],
            "volume": [1000.0, 1000.0, 1000.0, 1000.0, 1000.0, 1000.0, 2600.0],
        }
    )

    snapshot = evaluate_s1_exit(position, history.iloc[-1], history, volume_ratio=2.0, drop_pct=0.03)

    assert snapshot.triggered is True
    assert "S1" in snapshot.reason


def test_drip_exit_detects_ladder_volume() -> None:
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=8, freq="D"),
            "open": [10.0, 10.2, 10.5, 10.8, 11.2, 11.6, 11.5, 11.4],
            "high": [10.1, 10.3, 10.6, 10.9, 11.3, 11.9, 11.9, 11.85],
            "low": [9.9, 10.1, 10.4, 10.7, 11.1, 11.2, 11.0, 10.9],
            "close": [10.1, 10.3, 10.6, 10.9, 11.3, 11.8, 11.1, 10.95],
            "volume": [1000.0, 1100.0, 1000.0, 1200.0, 1300.0, 1400.0, 3000.0, 2300.0],
        }
    )

    snapshot = evaluate_drip_exit(history)

    assert snapshot.triggered is True
    assert 0.7 <= snapshot.ladder_ratio <= 0.85


def _make_yellow_break_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=130, freq="D")
    closes = [10.0 + index * 0.03 for index in range(129)] + [9.8]
    opens = [close for close in closes]
    highs = [close + 0.1 for close in closes]
    lows = [close - 0.1 for close in closes]
    volumes = [10_000.0] * len(closes)
    return pd.DataFrame(
        {
            "date": dates,
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volumes,
        }
    )
