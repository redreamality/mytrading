from __future__ import annotations

from types import SimpleNamespace

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.factors import build_brick_turn_snapshot
from mytrading.strategies import ZhixingBrickTurnStrategy


def test_brick_turn_factor_requires_strong_non_hammer_red() -> None:
    snapshot = build_brick_turn_snapshot(_make_brick_turn_frame())

    assert snapshot.passed is True
    assert snapshot.color_flip is True
    assert snapshot.strong_red is True
    assert snapshot.hammer_like is False
    assert snapshot.previous_green_count >= 4
    assert snapshot.cycle_ready is True


def test_brick_turn_factor_rejects_hammer_like_turn() -> None:
    df = _make_brick_turn_frame()
    last = df.index[-1]
    df.loc[last, "low"] = float(df.loc[last, "open"]) - 0.28

    snapshot = build_brick_turn_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.hammer_like is True


def test_brick_turn_factor_rejects_overheated_gap_volume() -> None:
    df = _make_brick_turn_frame()
    last = df.index[-1]
    prev_close = float(df.loc[last - 1, "close"])
    df.loc[last, "open"] = round(prev_close * 1.045, 4)
    df.loc[last, "close"] = round(prev_close * 1.09, 4)
    df.loc[last, "high"] = round(prev_close * 1.095, 4)
    df.loc[last, "volume"] = 400_000.0

    snapshot = build_brick_turn_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.gap_open_pct >= 0.04
    assert snapshot.volume_ratio > 25


def test_brick_turn_factor_rejects_far_above_yellow_line() -> None:
    df = _make_brick_turn_frame()
    last = df.index[-1]
    prev_close = float(df.loc[last - 1, "close"])
    df.loc[last, "open"] = round(prev_close * 1.003, 4)
    df.loc[last, "close"] = round(prev_close * 1.18, 4)
    df.loc[last, "high"] = round(prev_close * 1.185, 4)
    df.loc[last, "low"] = round(float(df.loc[last, "open"]) - 0.02, 4)

    snapshot = build_brick_turn_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.yellow_distance_pct > 0.10


def test_brick_turn_precompute_matches_select_single() -> None:
    strategy = ZhixingBrickTurnStrategy()
    good = _make_brick_turn_frame()
    hammer = _make_brick_turn_frame()
    hammer.loc[hammer.index[-1], "low"] = float(hammer.iloc[-1]["open"]) - 0.28
    day = good["date"].iloc[-1].date()

    signals = strategy.precompute_signals({"good": good, "hammer": hammer}, [day])

    assert signals == {"good": [day]}
    assert strategy.select_single(good) is True
    assert strategy.select_single(hammer) is False


def test_brick_turn_strategy_sell_signal_exits_on_green() -> None:
    strategy = ZhixingBrickTurnStrategy()
    history = _append_bar(_make_brick_turn_frame(), close_multiplier=0.985)
    current_bar = history.iloc[-1]
    position = SimpleNamespace(
        buy_date=history["date"].iloc[-2].date(),
        buy_price=float(history["open"].iloc[-1]),
        shares=1000,
        entry_context={},
    )

    should_exit, reason, sell_ratio = strategy.get_sell_signal(position, current_bar, history)

    assert should_exit is True
    assert sell_ratio == 1.0
    assert "翻绿" in reason


def test_brick_turn_backtest_records_signal_metadata() -> None:
    df = _append_bar(_make_brick_turn_frame(), close_multiplier=0.985)
    df = _append_bar(df, close_multiplier=0.99)
    strategy = ZhixingBrickTurnStrategy()
    engine = BacktestEngine(
        BacktestConfig(initial_capital=100_000, max_positions=1, position_size=1.0, holding_days=30)
    )

    result = engine.run(strategy, {"000001": df}, str(df["date"].iloc[0].date()), str(df["date"].iloc[-1].date()))

    assert result.trades
    assert result.trades[0].signal_family == "BRICK_TURN"
    assert "BRICK_TURN" in result.trades[0].factor_hits


def _make_brick_turn_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=130, freq="D")
    closes = [10.0]
    for _ in range(124):
        closes.append(round(closes[-1] * 1.0025, 4))
    for _ in range(4):
        closes.append(round(closes[-1] * 0.992, 4))
    closes.append(round(closes[-1] * 1.052, 4))
    opens = [round(value * 0.999, 4) for value in closes]
    highs = [round(value * 1.004, 4) for value in closes]
    lows = [round(value * 0.996, 4) for value in closes]
    last = len(closes) - 1
    opens[last] = round(closes[last - 1] * 1.003, 4)
    lows[last] = round(opens[last] - 0.02, 4)
    highs[last] = round(closes[last] + 0.02, 4)
    volumes = [10_000.0] * len(closes)
    volumes[last] = 15_000.0
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )


def _append_bar(df: pd.DataFrame, *, close_multiplier: float) -> pd.DataFrame:
    out = df.copy()
    prev = out.iloc[-1]
    close = round(float(prev["close"]) * close_multiplier, 4)
    open_price = round(float(prev["close"]) * 0.998, 4)
    row = {
        "date": pd.Timestamp(prev["date"]) + pd.Timedelta(days=1),
        "open": open_price,
        "high": round(max(open_price, close) * 1.002, 4),
        "low": round(min(open_price, close) * 0.998, 4),
        "close": close,
        "volume": 12_000.0,
    }
    return pd.concat([out, pd.DataFrame([row])], ignore_index=True)
