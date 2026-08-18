from __future__ import annotations

import pandas as pd

from mytrading.factors import build_key_k_breakout_snapshot
from mytrading.strategies import ZhixingB2KeyKStrategy, ZhixingKeyKBreakoutStrategy, get_strategy


def test_key_k_breakout_detects_volume_breakout_range() -> None:
    df = _make_key_k_frame()
    snapshot = build_key_k_breakout_snapshot(df)

    assert snapshot.passed is True
    assert snapshot.pct_change >= 0.04
    assert snapshot.volume_ratio >= 1.5
    assert snapshot.breakout_margin_pct >= 0.0
    assert snapshot.management_low < snapshot.management_mid < snapshot.management_high


def test_key_k_breakout_rejects_wide_prior_range() -> None:
    df = _make_key_k_frame()
    df.loc[len(df) - 15, "low"] = float(df["low"].iloc[-15]) * 0.55
    snapshot = build_key_k_breakout_snapshot(df)

    assert snapshot.passed is False


def test_key_k_strategy_registration_and_context() -> None:
    strategy = get_strategy("zhixing_key_k_breakout")
    df = _make_key_k_frame()

    assert isinstance(strategy.inner, ZhixingKeyKBreakoutStrategy)
    assert strategy.select_single(df) is True
    assert strategy.get_factor_hits(df) == [
        "KEY_K_BREAKOUT",
        "VOLUME_CONFIRM",
        "RANGE_BREAKOUT",
        "ZX_WHITE_ABOVE_YELLOW",
        "CLOSE_ABOVE_ZX_YELLOW",
    ]
    assert strategy.get_entry_context(df)["use_zhixing_lifecycle"] is True


def test_key_k_strategy_red_layer_gate_can_block_pure_factor() -> None:
    df = _make_downtrend_key_k_frame()
    strategy = ZhixingKeyKBreakoutStrategy()
    pure_strategy = ZhixingKeyKBreakoutStrategy()
    pure_strategy.require_red_layer_uptrend = False

    assert build_key_k_breakout_snapshot(df).passed is True
    assert pure_strategy.select_single(df) is True
    assert strategy.select_single(df) is False


def test_key_k_precompute_matches_strategy_filter() -> None:
    good = _make_key_k_frame()
    blocked = _make_downtrend_key_k_frame()
    day = good["date"].iloc[-1].date()
    strategy = ZhixingKeyKBreakoutStrategy()
    signals = strategy.precompute_signals({"good": good, "blocked": blocked}, [day])

    assert signals == {"good": [day]}


def test_b2_key_k_strategy_requires_b2_confirmation() -> None:
    strategy = get_strategy("zhixing_b2_key_k")

    assert isinstance(strategy.inner, ZhixingB2KeyKStrategy)
    assert strategy.select_single(_make_b2_key_k_frame()) is True
    assert strategy.select_single(_make_key_k_frame()) is False


def test_b2_key_k_precompute_filters_key_k_only_signal() -> None:
    good = _make_b2_key_k_frame()
    day = good["date"].iloc[-1].date()
    strategy = ZhixingB2KeyKStrategy()
    signals = strategy.precompute_signals({"good": good, "key_only": _make_key_k_frame()}, [day])

    assert signals == {"good": [day]}


def _make_key_k_frame() -> pd.DataFrame:
    closes = [10.0 + index * 0.012 for index in range(130)]
    closes.append(round(closes[-1] * 1.052, 4))
    return _frame_from_closes(closes, signal_volume=24_000.0)


def _make_downtrend_key_k_frame() -> pd.DataFrame:
    closes: list[float] = []
    closes.extend([12.0 - index * 0.045 for index in range(90)])
    closes.extend([7.95 + index * 0.006 for index in range(40)])
    closes.append(round(closes[-1] * 1.055, 4))
    return _frame_from_closes(closes, signal_volume=24_000.0)


def _make_b2_key_k_frame() -> pd.DataFrame:
    n_uptrend = 146
    dates = pd.date_range("2024-01-01", periods=n_uptrend + 4, freq="D")
    closes = [10.0 + index * 0.027 for index in range(n_uptrend)]
    closes += [closes[-1] - 0.20, closes[-1] - 0.45, closes[-1] - 0.70]
    closes.append(14.05)
    opens = closes.copy()
    highs = [value + 0.06 for value in closes]
    lows = [value - 0.06 for value in closes]
    volumes = [10_000.0] * (n_uptrend + 3) + [16_000.0]
    opens[-1] = round(closes[-2] * 1.001, 4)
    highs[-1] = round(closes[-1] * 1.005, 4)
    lows[-1] = round(opens[-1] - 0.04, 4)
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )


def _frame_from_closes(closes: list[float], *, signal_volume: float) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    opens = [round(value * 0.998, 4) for value in closes]
    highs = [round(value * 1.004, 4) for value in closes]
    lows = [round(value * 0.996, 4) for value in closes]
    volumes = [10_000.0] * len(closes)
    today = len(closes) - 1
    opens[today] = round(closes[today - 1] * 1.002, 4)
    highs[today] = round(closes[today] * 1.006, 4)
    lows[today] = round(opens[today] * 0.998, 4)
    volumes[today] = signal_volume
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )
