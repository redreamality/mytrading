from __future__ import annotations

from datetime import date

import pandas as pd

import mytrading.factors.b1_setup as b1_setup
from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.close_decision.model_portfolio import ModelPosition
from mytrading.close_decision.zhixing_lifecycle import evaluate_zhixing_lifecycle
from mytrading.strategies import BBIKDJLineLifecycleStrategy, BBIKDJStrategy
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


def test_line_lifecycle_removes_60_day_reward_risk_gate() -> None:
    base = BBIKDJStrategy()
    line = BBIKDJLineLifecycleStrategy()
    frame = _with_line_uptrend(_without_prior_high_reward(_stable_lady_frame()))
    day = frame["date"].iloc[-1]

    assert base.select_single(frame) is False
    assert base.get_factor_snapshots(frame)["b1_setup"]["reward_risk_ok"] is False
    assert line.select_single(frame) is True
    assert line.precompute_signals({"000001": frame}, [day]) == {"000001": [day]}
    snapshots = line.get_factor_snapshots(frame)
    assert snapshots["line_lifecycle_entry"]["sixty_day_filters_removed"] is True
    assert snapshots["line_lifecycle_entry"]["diagnostic_reward_risk_ok"] is False


def test_line_lifecycle_requires_yellow_white_uptrend() -> None:
    strategy = BBIKDJLineLifecycleStrategy()
    frame = _without_prior_high_reward(_stable_lady_frame())
    frame["zx_yellow"] = frame["close"] + 0.30
    frame["zx_white"] = frame["close"] + 0.10

    assert strategy.select_single(frame) is False


def test_line_lifecycle_raw_ohlcv_precompute_matches_select_single() -> None:
    strategy = BBIKDJLineLifecycleStrategy()
    frame = _raw_line_lifecycle_frame()
    day = frame["date"].iloc[-1]

    assert strategy.precompute_signals({"000001": frame}, [day]) == {"000001": [day]}
    assert strategy.select_single(frame) is True


def test_line_lifecycle_backtest_exits_full_position_on_white_line() -> None:
    strategy = BBIKDJLineLifecycleStrategy()
    frame = _line_lifecycle_trade_frame()
    engine = BacktestEngine(BacktestConfig(initial_capital=100_000, max_positions=1, position_size=1.0))

    result = engine.run(strategy, {"000001": frame}, "2024-01-01", "2024-04-05")

    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.buy_signal_date == "2024-03-30"
    assert trade.reason_key == "white_line_exit"
    assert trade.decision_layer == "yellow"
    assert trade.lifecycle_state["use_line_defense_lifecycle"] is True
    assert trade.lifecycle_state["signal_family"] == "B1"


def test_stable_lady_blocks_recent_s1_before_selection_date() -> None:
    strategy = BBIKDJStrategy(s1_lookback_days=5)
    lifecycle = BBIKDJLineLifecycleStrategy(s1_lookback_days=5)
    frame = _with_prior_s1(_stable_lady_frame(), days_before=2)
    day = frame["date"].iloc[-1]

    assert strategy.select_single(frame) is False
    assert lifecycle.select_single(frame) is False
    assert strategy.precompute_signals({"000001": frame}, [day]) == {}


def test_stable_lady_s1_guard_uses_configured_lookback_window() -> None:
    strategy = BBIKDJStrategy(s1_lookback_days=5)
    frame = _with_prior_s1(_stable_lady_frame(), days_before=6)

    assert strategy.select_single(frame) is True


def test_stable_lady_initial_stop_uses_entry_low_buffer() -> None:
    strategy = BBIKDJStrategy(stop_buffer_pct=0.015)
    frame = _stable_lady_frame()
    expected = float(frame["low"].iloc[-1]) - 0.05

    assert strategy.get_initial_stop_price(frame) == expected
    assert strategy.get_entry_context(frame)["use_release_profit_lifecycle"] is False
    assert strategy.get_entry_context(frame)["use_line_defense_lifecycle"] is False
    assert strategy.get_entry_context(frame)["patience_days"] == 5
    assert strategy.get_entry_context(frame)["post_rise_exit_activate_profit"] == 0.03


def test_stable_lady_exit_parameters_are_configurable() -> None:
    strategy = BBIKDJStrategy(
        post_rise_exit_activate_profit=0.05,
        early_no_rise_days=7,
        entry_low_stop_tick_buffer=0.0,
    )
    frame = _stable_lady_frame()
    context = strategy.get_entry_context(frame)
    stop = strategy.get_stop_loss()
    position = PositionInfo("000001", date(2024, 1, 2), 10.0, 1000, {"entry_buy_bar_low": 9.8})

    assert context["post_rise_exit_activate_profit"] == 0.05
    assert context["patience_days"] == 7
    assert strategy.get_initial_stop_price(frame) == float(frame["low"].iloc[-1])
    assert stop.should_exit(position, pd.Series({"close": 9.79}), pd.DataFrame())[0] is True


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


def test_stable_lady_holds_two_below_bbi_before_post_rise_activation() -> None:
    strategy = BBIKDJStrategy()
    history = _two_below_bbi_frame()
    position = PositionInfo("000001", date(2024, 1, 1), 10.0, 1000, {})

    signal = strategy.get_sell_signal(position, history.iloc[-1], history)

    assert signal == (False, "")


def test_stable_lady_exits_after_two_closes_below_bbi_after_rise() -> None:
    strategy = BBIKDJStrategy()
    history = _two_below_bbi_after_rise_frame()
    position = PositionInfo("000001", date(2024, 1, 1), 10.0, 1000, {})

    signal = strategy.get_sell_signal(position, history.iloc[-1], history)

    assert signal[0] is True
    assert "连续2日跌破BBI" in signal[1]


def test_stable_lady_two_below_bbi_starts_after_buy_date() -> None:
    strategy = BBIKDJStrategy()
    history = _two_below_bbi_after_rise_frame()
    position = PositionInfo("000001", date(2024, 1, 30), 9.0, 1000, {})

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


def _with_prior_s1(frame: pd.DataFrame, *, days_before: int) -> pd.DataFrame:
    out = frame.copy()
    idx = len(out) - 1 - days_before
    close = float(out.at[idx, "close"])
    out.at[idx, "open"] = close / 0.95
    out.at[idx, "volume"] = 25000.0
    return out


def _raw_line_lifecycle_frame() -> pd.DataFrame:
    signal = _stable_lady_frame()
    dates = pd.date_range(
        end=pd.Timestamp(signal["date"].iloc[0]) - pd.Timedelta(days=1),
        periods=80,
        freq="D",
    )
    closes = [6.0 + index * 0.05 for index in range(80)]
    prefix = pd.DataFrame(
        {
            "date": dates.date,
            "open": [value + 0.03 for value in closes],
            "high": [value + 0.2 for value in closes],
            "low": [value - 0.2 for value in closes],
            "close": closes,
            "volume": [10000.0] * len(closes),
        }
    )
    return pd.concat([prefix, signal], ignore_index=True)


def _without_prior_high_reward(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out["high"] = out["close"] + 0.2
    return out


def _with_line_uptrend(frame: pd.DataFrame, *, start: int = 0) -> pd.DataFrame:
    out = frame.copy()
    out["zx_yellow"] = out["close"] + 0.30
    out["zx_white"] = out["close"] + 0.10
    out.loc[out.index[start:], "zx_yellow"] = out.loc[out.index[start:], "close"] - 0.60
    out.loc[out.index[start:], "zx_white"] = out.loc[out.index[start:], "close"] - 0.30
    return out


def _line_lifecycle_trade_frame() -> pd.DataFrame:
    signal = _with_line_uptrend(
        _without_prior_high_reward(_stable_lady_frame()),
        start=89,
    )
    last = float(signal["close"].iloc[-1])
    extra = pd.DataFrame(
        {
            "date": pd.date_range("2024-03-31", periods=3, freq="D").date,
            "open": [last, last * 1.045, last * 1.035],
            "high": [last * 1.045, last * 1.055, last * 1.04],
            "low": [last * 0.99, last * 1.025, last * 1.02],
            "close": [last * 1.04, last * 1.035, last * 1.03],
            "volume": [10000.0, 10000.0, 10000.0],
            "zx_yellow": [last * 0.96, last * 0.97, last * 0.97],
            "zx_white": [last * 1.01, last * 1.04, last * 1.02],
        }
    )
    return pd.concat([signal, extra], ignore_index=True)


def _profit_trim_frame() -> pd.DataFrame:
    closes = [10.0] * 25 + [10.5, 11.0, 11.5, 12.0, 12.5]
    return _price_frame(closes)


def _two_below_bbi_frame() -> pd.DataFrame:
    return _price_frame([10.0] * 28 + [9.7, 9.6])


def _two_below_bbi_after_rise_frame() -> pd.DataFrame:
    return _price_frame([10.0] * 20 + [10.3] * 8 + [9.7, 9.6])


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
