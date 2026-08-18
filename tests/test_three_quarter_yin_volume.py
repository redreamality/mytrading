from __future__ import annotations

import pandas as pd

from conftest import make_position
from mytrading.factors import build_three_quarter_yin_volume_snapshot
from mytrading.strategies import ZhixingB2ThreeQuarterExitStrategy, get_strategy


def test_three_quarter_yin_volume_triggers_after_breakout() -> None:
    df = _make_three_quarter_frame()
    snapshot = build_three_quarter_yin_volume_snapshot(df)

    assert snapshot.triggered is True
    assert snapshot.prior_pct_change >= 0.04
    assert snapshot.prior_breakout_margin_pct >= 0.0
    assert 0.65 <= snapshot.volume_to_breakout_ratio <= 0.85
    assert snapshot.decline_pct < -0.002


def test_three_quarter_yin_volume_ignores_near_zero_close() -> None:
    df = _make_three_quarter_frame()
    prior_close = float(df["close"].iloc[-2])
    df.loc[len(df) - 1, "close"] = prior_close * 0.999

    snapshot = build_three_quarter_yin_volume_snapshot(df)

    assert snapshot.triggered is False
    assert snapshot.decline_pct > -0.002


def test_three_quarter_yin_volume_requires_prior_breakout_position() -> None:
    df = _make_three_quarter_frame()
    df.loc[len(df) - 8, "high"] = float(df["close"].iloc[-2]) * 1.05

    snapshot = build_three_quarter_yin_volume_snapshot(df)

    assert snapshot.triggered is False
    assert snapshot.prior_breakout_margin_pct < 0.0


def test_three_quarter_yin_volume_rejects_wrong_volume_band() -> None:
    df = _make_three_quarter_frame()
    df.loc[len(df) - 1, "volume"] = float(df["volume"].iloc[-2]) * 0.95

    snapshot = build_three_quarter_yin_volume_snapshot(df)

    assert snapshot.triggered is False
    assert snapshot.volume_to_breakout_ratio > 0.85


def test_b2_three_quarter_exit_strategy_is_registered() -> None:
    strategy = get_strategy("zhixing_b2_three_quarter_exit")

    assert isinstance(strategy.inner, ZhixingB2ThreeQuarterExitStrategy)


def test_b2_three_quarter_exit_triggers_after_entry() -> None:
    history = _make_three_quarter_frame()
    position = make_position(buy_date=history["date"].iloc[-2].date())
    strategy = ZhixingB2ThreeQuarterExitStrategy()

    should_exit, reason, sell_ratio = strategy.get_sell_signal(position, history.iloc[-1], history)

    assert should_exit is True
    assert sell_ratio == 1.0
    assert "四分之三阴量线" in reason


def test_b2_three_quarter_exit_ignores_pattern_before_entry() -> None:
    history = _make_three_quarter_frame()
    position = make_position(buy_date=history["date"].iloc[-1].date())
    strategy = ZhixingB2ThreeQuarterExitStrategy()

    assert strategy.get_sell_signal(position, history.iloc[-1], history) == (False, "")


def _make_three_quarter_frame() -> pd.DataFrame:
    closes = [10.0 + index * 0.02 for index in range(25)]
    closes.append(round(closes[-1] * 1.05, 4))
    closes.append(round(closes[-1] * 0.975, 4))
    dates = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    opens = [round(value * 0.998, 4) for value in closes]
    highs = [round(value * 1.004, 4) for value in closes]
    lows = [round(value * 0.996, 4) for value in closes]
    volumes = [10_000.0] * len(closes)
    breakout_idx = len(closes) - 2
    today_idx = len(closes) - 1
    opens[breakout_idx] = round(closes[breakout_idx - 1] * 1.002, 4)
    highs[breakout_idx] = round(closes[breakout_idx] * 1.005, 4)
    volumes[breakout_idx] = 20_000.0
    opens[today_idx] = round(closes[today_idx - 1] * 0.998, 4)
    highs[today_idx] = round(opens[today_idx] * 1.002, 4)
    volumes[today_idx] = 15_000.0
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )
