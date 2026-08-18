from __future__ import annotations

import pandas as pd

from mytrading.factors import (
    build_b2_confirmation_snapshot,
    build_b2_disaster_rebuild_snapshot,
    build_b2_eager_move_snapshot,
)
from mytrading.strategies import (
    ZhixingB2DisasterRebuildStrategy,
    ZhixingB2EagerMoveStrategy,
    get_strategy,
)


def test_b2_disaster_rebuild_detects_yellow_pullback() -> None:
    df = _make_disaster_rebuild_frame()
    snapshot = build_b2_disaster_rebuild_snapshot(df)

    assert build_b2_confirmation_snapshot(df).passed is True
    assert snapshot.passed is True
    assert snapshot.prior_bull_offset < 0
    assert snapshot.pullback_yellow_distance_pct <= 0.03
    assert snapshot.pullback_volume_ratio <= 0.85


def test_b2_disaster_rebuild_rejects_expansive_pullback() -> None:
    df = _make_disaster_rebuild_frame()
    first_idx = len(df) - 10
    df.loc[first_idx + 2:len(df) - 2, "volume"] = 20_000.0

    snapshot = build_b2_disaster_rebuild_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.pullback_volume_ratio > 0.85


def test_b2_eager_move_detects_tight_red_fat_platform() -> None:
    df = _make_eager_move_frame()
    snapshot = build_b2_eager_move_snapshot(df)

    assert build_b2_confirmation_snapshot(df).passed is True
    assert snapshot.passed is True
    assert snapshot.prior_range_pct <= 0.22
    assert snapshot.red_green_volume_ratio >= 1.15


def test_b2_eager_move_rejects_wide_platform() -> None:
    df = _make_eager_move_frame()
    df.loc[len(df) - 20, "low"] = float(df["low"].iloc[-20]) * 0.75

    snapshot = build_b2_eager_move_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.prior_range_pct > 0.22


def test_b2_structure_strategies_are_registered_and_precomputed() -> None:
    disaster = _make_disaster_rebuild_frame()
    eager = _make_eager_move_frame()
    disaster_day = disaster["date"].iloc[-1].date()
    eager_day = eager["date"].iloc[-1].date()
    disaster_strategy = get_strategy("zhixing_b2_disaster_rebuild")
    eager_strategy = get_strategy("zhixing_b2_eager_move")

    assert isinstance(disaster_strategy.inner, ZhixingB2DisasterRebuildStrategy)
    assert isinstance(eager_strategy.inner, ZhixingB2EagerMoveStrategy)
    assert disaster_strategy.select_single(disaster) is True
    eager_strategy.inner.require_red_layer_uptrend = False
    assert eager_strategy.inner.select_single(eager) is True
    assert eager_strategy.select_single(eager) is False
    assert disaster_strategy.precompute_signals({"hit": disaster}, [disaster_day]) == {"hit": [disaster_day]}
    assert eager_strategy.inner.precompute_signals({"hit": eager}, [eager_day]) == {"hit": [eager_day]}
    assert eager_strategy.precompute_signals({"hit": eager}, [eager_day]) == {}


def _make_disaster_rebuild_frame() -> pd.DataFrame:
    closes: list[float] = []
    price = 10.0
    for _ in range(125):
        price *= 1.002
        closes.append(round(price, 4))
    closes.append(round(closes[-1] * 1.055, 4))
    for mult in [0.985, 0.982, 0.98, 0.988, 0.992, 0.996, 1.0, 1.005]:
        closes.append(round(closes[-1] * mult, 4))
    closes.append(round(closes[-1] * 1.045, 4))
    return _frame_from_closes(closes, first_bull_idx=125)


def _make_eager_move_frame() -> pd.DataFrame:
    closes: list[float] = []
    price = 10.0
    for _ in range(120):
        price *= 1.001
        closes.append(round(price, 4))
    for idx in range(30):
        drift = -0.012 if idx > 22 else -0.002 + (0.004 if idx % 2 == 0 else -0.004)
        price *= 1 + drift
        closes.append(round(price, 4))
    closes.append(round(closes[-1] * 1.055, 4))
    return _frame_from_closes(closes, platform_start=len(closes) - 31)


def _frame_from_closes(
    closes: list[float],
    *,
    first_bull_idx: int | None = None,
    platform_start: int | None = None,
) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    opens = [round(value * 0.999, 4) for value in closes]
    highs = [round(value * 1.004, 4) for value in closes]
    lows = [round(value * 0.996, 4) for value in closes]
    volumes = [10_000.0] * len(closes)
    today = len(closes) - 1
    signal_indices = [today] if first_bull_idx is None else [first_bull_idx, today]
    for idx in signal_indices:
        opens[idx] = round(closes[idx - 1] * 1.001, 4)
        highs[idx] = round(closes[idx] * 1.005, 4)
        lows[idx] = round(opens[idx] - 0.04, 4)
        volumes[idx] = 18_000.0
    if first_bull_idx is not None:
        for idx in range(first_bull_idx + 1, today):
            volumes[idx] = 7_000.0
    if platform_start is not None:
        for idx in range(platform_start, today):
            volumes[idx] = 13_000.0 if closes[idx] >= opens[idx] else 7_000.0
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )
