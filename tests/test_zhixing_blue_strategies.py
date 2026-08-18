"""知行蓝层策略的"红层 ∧ 蓝层"组合行为。"""
from __future__ import annotations

from types import SimpleNamespace

import pandas as pd

from mytrading.strategies import ZhixingB2ParallelStrategy, ZhixingB2Strategy, get_strategy


def test_red_layer_gate_blocks_blue_signal_in_downtrend() -> None:
    """蓝层 b2_confirmation 单独命中，但红层 zx 上行不成立 → 策略层拦下。"""
    df = _make_downtrend_bounce_df()
    strategy = ZhixingB2Strategy()

    assert strategy.select_single(df) is False


def test_red_layer_gate_can_be_disabled_for_pure_blue_test() -> None:
    """允许显式关闭红层 gate，让蓝层因子单独被检验。"""
    df = _make_downtrend_bounce_df()
    strategy = ZhixingB2Strategy()
    strategy.require_red_layer_uptrend = False

    assert strategy.select_single(df) is True


def test_b2_parallel_strategy_is_registered_with_yellow_lifecycle(monkeypatch) -> None:
    strategy = get_strategy("zhixing_b2_parallel")
    assert isinstance(strategy.inner, ZhixingB2ParallelStrategy)
    strategy.inner.require_red_layer_uptrend = False
    monkeypatch.setattr(strategy.inner, "_build_snapshot", lambda hist: _passed_parallel_snapshot())
    df = _make_downtrend_bounce_df()

    assert strategy.inner.select_single(df) is True
    assert strategy.select_single(df) is False
    assert strategy.inner.get_factor_hits(df) == ["B2_PARALLEL", "PARALLEL_CANNON", "VOLUME_CONTRACTION"]
    assert strategy.inner.get_entry_context(df)["use_zhixing_lifecycle"] is True


def test_b2_parallel_precompute_matches_red_layer_gate() -> None:
    good = _make_b2_parallel_frame()
    day = good["date"].iloc[-1].date()
    strategy = ZhixingB2ParallelStrategy()
    signals = strategy.precompute_signals(
        {
            "good": good,
            "blocked": _make_b2_parallel_downtrend_frame(),
        },
        [day],
    )

    assert signals == {"good": [day]}


def test_b2_precompute_matches_red_layer_gate() -> None:
    good = _make_b2_parallel_frame()
    day = good["date"].iloc[-1].date()
    strategy = ZhixingB2Strategy()
    signals = strategy.precompute_signals(
        {
            "good": good,
            "blocked": _make_b2_parallel_downtrend_frame(),
        },
        [day],
    )

    assert signals == {"good": [day]}


def _passed_parallel_snapshot() -> SimpleNamespace:
    return SimpleNamespace(
        passed=True,
        today_pct_change=0.045,
        today_volume_ratio=1.8,
        first_bull_offset=-5,
        first_bull_pct_change=0.05,
        first_bull_volume_ratio=1.8,
        consolidation_max_vol_ratio=0.45,
        center_shift_pct=0.01,
    )


def _make_downtrend_bounce_df() -> pd.DataFrame:
    """长下跌后 4% 反弹：单看 B2 阳线满足，但红层 zx 上行不成立。"""
    dates = pd.date_range("2024-01-01", periods=40, freq="D")
    closes = [10.0 - index * 0.06 for index in range(38)] + [7.5, 7.8]
    opens = closes.copy()
    highs = [value + 0.08 for value in closes]
    lows = [value - 0.08 for value in closes]
    volumes = [10_000.0] * 38 + [11_000.0, 18_000.0]
    opens[-1] = 7.52
    highs[-1] = 7.82
    lows[-1] = 7.49
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )


def _make_b2_parallel_frame() -> pd.DataFrame:
    base_n = 124
    closes = [10.0]
    for _ in range(base_n - 1):
        closes.append(round(closes[-1] * 1.002, 4))
    closes.extend(
        [
            round(closes[-1] * 1.05, 4),
            round(closes[-1] * 0.995, 4),
            round(closes[-1] * 0.998, 4),
            round(closes[-1] * 1.001, 4),
            round(closes[-1] * 0.999, 4),
            round(closes[-1] * 1.045, 4),
        ]
    )
    return _build_parallel_frame(closes, first_bull_idx=base_n)


def _make_b2_parallel_downtrend_frame() -> pd.DataFrame:
    plateau, decline = 80, 40
    closes = [10.0] * plateau
    for index in range(decline):
        closes.append(round(10.0 - (index + 1) * 0.075, 4))
    closes.extend(
        [
            round(closes[-1] * 1.05, 4),
            round(closes[-1] * 0.995, 4),
            round(closes[-1] * 0.998, 4),
            round(closes[-1] * 1.001, 4),
            round(closes[-1] * 0.999, 4),
            round(closes[-1] * 1.045, 4),
        ]
    )
    return _build_parallel_frame(closes, first_bull_idx=plateau + decline)


def _build_parallel_frame(closes: list[float], *, first_bull_idx: int) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    today_idx = len(closes) - 1
    opens = [round(value * 0.999, 4) for value in closes]
    highs = [round(value * 1.005, 4) for value in closes]
    lows = [round(value * 0.995, 4) for value in closes]
    for idx in [first_bull_idx, today_idx]:
        opens[idx] = round(closes[idx - 1] * 1.001, 4)
        highs[idx] = round(closes[idx] * 1.005, 4)
        lows[idx] = round(opens[idx] - 0.05, 4)

    volumes = [10_000.0] * len(closes)
    volumes[first_bull_idx] = 18_000.0
    for idx in range(first_bull_idx + 1, today_idx):
        volumes[idx] = 7_000.0
    volumes[today_idx] = 18_000.0
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )
