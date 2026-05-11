from __future__ import annotations

from datetime import date

import pandas as pd

import mytrading.factors.b1_setup as b1_setup
from mytrading.close_decision.model_portfolio import ModelPosition
from mytrading.close_decision.zhixing_lifecycle import evaluate_zhixing_lifecycle
from mytrading.strategies import BBIKDJStrategy
from mytrading.stoploss import PositionInfo


def test_stable_lady_uses_j_13_as_hard_gate() -> None:
    strategy = BBIKDJStrategy()
    passed = _stable_lady_frame()
    failed = _stable_lady_frame(drop_days=6)

    assert strategy.select_single(passed) is True
    assert strategy.get_factor_snapshots(passed)["b1_setup"]["j_value"] <= 13
    assert strategy.select_single(failed) is False
    assert strategy.get_factor_snapshots(failed)["b1_setup"]["j_value"] > 13


def test_stable_lady_dif_is_score_only(monkeypatch) -> None:
    frame = _stable_lady_frame()

    def negative_dif(df: pd.DataFrame, *args, **kwargs) -> pd.Series:
        return pd.Series([-1.0] * len(df), index=df.index)

    monkeypatch.setattr(b1_setup, "compute_dif", negative_dif)
    strategy = BBIKDJStrategy()
    snapshot = strategy.get_factor_snapshots(frame)["b1_setup"]

    assert snapshot["passed"] is True
    assert snapshot["dif_value"] == -1.0
    assert "DIF_POSITIVE_SCORE" not in strategy.get_factor_hits(frame)


def test_stable_lady_precompute_matches_select_single() -> None:
    strategy = BBIKDJStrategy()
    frame = _stable_lady_frame()
    day = frame["date"].iloc[-1]

    precomputed = strategy.precompute_signals({"000001": frame}, [day])

    assert strategy.select_single(frame) is True
    assert precomputed == {"000001": [day]}


def test_stable_lady_initial_stop_uses_entry_low_buffer() -> None:
    strategy = BBIKDJStrategy(stop_buffer_pct=0.015)
    frame = _stable_lady_frame()
    expected = float(frame["low"].iloc[-1]) - 0.05

    assert strategy.get_initial_stop_price(frame) == expected
    assert strategy.get_entry_context(frame)["use_release_profit_lifecycle"] is False
    assert strategy.get_entry_context(frame)["use_line_defense_lifecycle"] is False


def test_stable_lady_tick_stop_uses_close_for_eod_decision() -> None:
    strategy = BBIKDJStrategy()
    stop = strategy.get_stop_loss()
    position = PositionInfo(
        "000001",
        date(2024, 1, 2),
        10.0,
        1000,
        {"entry_buy_bar_low": 9.8},
    )
    bar = pd.Series({"date": date(2024, 1, 3), "low": 9.7, "close": 9.9})

    assert stop.should_exit(position, bar, pd.DataFrame([bar])) == (False, "")


def test_stable_lady_trims_when_far_from_bbi_and_j_high() -> None:
    strategy = BBIKDJStrategy(profit_bbi_distance_pct=0.03, profit_j_threshold=70)
    history = _profit_trim_frame()
    position = PositionInfo("000001", date(2024, 1, 1), 10.0, 1000, {})

    first = strategy.get_sell_signal(position, history.iloc[-1], history)
    second = strategy.get_sell_signal(position, history.iloc[-1], history)

    assert first[0] is True and first[2] == 0.5
    assert second[0] is True and second[2] == 0.5
    assert position.entry_context["lady_first_trim_done"] is True
    assert position.entry_context["lady_second_trim_done"] is True


def test_stable_lady_exits_after_two_closes_below_bbi() -> None:
    strategy = BBIKDJStrategy()
    history = _two_below_bbi_frame()
    position = PositionInfo("000001", date(2024, 1, 1), 10.0, 1000, {})

    signal = strategy.get_sell_signal(position, history.iloc[-1], history)

    assert signal[0] is True
    assert "连续2日跌破BBI" in signal[1]


def test_stable_lady_two_below_bbi_starts_after_buy_date() -> None:
    strategy = BBIKDJStrategy()
    history = _two_below_bbi_frame()
    position = PositionInfo("000001", date(2024, 1, 30), 10.0, 1000, {})

    signal = strategy.get_sell_signal(position, history.iloc[-1], history)

    assert signal == (False, "")


def test_stable_lady_can_disable_generic_release_profit_lifecycle() -> None:
    history = _release_profit_frame()
    position = ModelPosition(
        code="000001",
        strategy_name="bbi_kdj",
        strategy_alias="少妇战法",
        strategy_params={},
        entry_date="2024-01-01",
        entry_price=10.0,
        shares=1000,
        current_price=10.6,
        entry_context={
            "signal_family": "B1",
            "use_zhixing_lifecycle": True,
            "use_release_profit_lifecycle": False,
            "patience_days": 10,
        },
        initial_stop_price=9.8,
        initial_stop_source="entry_low_buffer",
        exit_plan=[],
        profile={},
        rationale=[],
    )

    decision = evaluate_zhixing_lifecycle(position, history)

    assert decision is None or decision.reason_key != "release_profit_trim"


def _stable_lady_frame(drop_days: int = 7) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=90, freq="D")
    closes = [10 + index * 0.07 for index in range(90 - drop_days)]
    for _ in range(drop_days):
        closes.append(closes[-1] - 0.05)
    highs = [value + 0.2 for value in closes]
    highs[40] = closes[-1] + 3.0
    return pd.DataFrame(
        {
            "date": [d.date() for d in dates],
            "open": [value + 0.03 for value in closes],
            "high": highs,
            "low": [value - 0.2 for value in closes],
            "close": closes,
            "volume": [10000.0] * len(closes),
        }
    )


def _profit_trim_frame() -> pd.DataFrame:
    closes = [10.0] * 25 + [10.5, 11.0, 11.5, 12.0, 12.5]
    return _price_frame(closes)


def _two_below_bbi_frame() -> pd.DataFrame:
    return _price_frame([10.0] * 28 + [9.7, 9.6])


def _release_profit_frame() -> pd.DataFrame:
    return _price_frame([10.0, 10.8, 11.0, 10.9, 10.6])


def _price_frame(closes: list[float]) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    return pd.DataFrame(
        {
            "date": [d.date() for d in dates],
            "open": closes,
            "high": [value + 0.1 for value in closes],
            "low": [value - 0.1 for value in closes],
            "close": closes,
            "volume": [1000.0] * len(closes),
        }
    )
