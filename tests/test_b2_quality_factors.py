from __future__ import annotations

import pandas as pd

from mytrading.factors import (
    active_market_bullish_dates,
    build_double_thirty_snapshot,
)
from mytrading.strategies import (
    ZhixingB2EagerActiveMarketStrategy,
    ZhixingB2EagerDouble30ActiveStrategy,
    ZhixingB2EagerDouble30Strategy,
    ZhixingB2QualitySuiteStrategy,
    get_strategy,
)


def test_double_thirty_passes_reasonable_accumulation_wave() -> None:
    df = _with_turnover(_make_eager_move_frame(), turnover=3.0)

    snapshot = build_double_thirty_snapshot(df)

    assert snapshot.passed is True
    assert snapshot.bull_turnover_pct <= 40.0


def test_double_thirty_rejects_excessive_turnover() -> None:
    df = _with_turnover(_make_eager_move_frame(), turnover=45.0)

    snapshot = build_double_thirty_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.bull_turnover_pct > 40.0


def test_active_market_bullish_dates_detects_amount_expansion() -> None:
    days = pd.date_range("2024-01-01", periods=4, freq="D")
    data = {
        "a": _amount_frame(days, [100, 103, 110, 116]),
        "b": _amount_frame(days, [100, 103, 110, 116]),
    }

    bullish = active_market_bullish_dates(data, [day.date() for day in days])

    assert days[1].date() in bullish
    assert days[2].date() in bullish


def test_b2_quality_strategies_are_registered_and_precomputed() -> None:
    df = _with_turnover(_make_eager_move_frame(), turnover=3.0, amount=100.0)
    day = df["date"].iloc[-1].date()
    previous = df["date"].iloc[-2].date()
    df.loc[df.index[-2], "amount"] = 100.0
    df.loc[df.index[-1], "amount"] = 105.0

    double30 = get_strategy("zhixing_b2_eager_double30")
    active = get_strategy("zhixing_b2_eager_active_market")
    combo = get_strategy("zhixing_b2_eager_double30_active")

    assert isinstance(double30.inner, ZhixingB2EagerDouble30Strategy)
    assert isinstance(active.inner, ZhixingB2EagerActiveMarketStrategy)
    assert isinstance(combo.inner, ZhixingB2EagerDouble30ActiveStrategy)
    double30.inner.require_red_layer_uptrend = False
    active.inner.require_red_layer_uptrend = False
    combo.inner.require_red_layer_uptrend = False
    assert double30.inner.precompute_signals({"hit": df}, [day]) == {"hit": [day]}
    assert active.inner.precompute_signals({"hit": df}, [previous, day]) == {"hit": [day]}
    assert combo.inner.precompute_signals({"hit": df}, [previous, day]) == {"hit": [day]}
    assert double30.precompute_signals({"hit": df}, [day]) == {}


def test_b2_quality_suite_accepts_eager_double30_or_disaster_rebuild() -> None:
    eager = _with_turnover(_make_eager_move_frame(), turnover=3.0)
    disaster = _with_turnover(_make_disaster_rebuild_frame(), turnover=3.0)
    eager_day = eager["date"].iloc[-1].date()
    disaster_day = disaster["date"].iloc[-1].date()
    strategy = get_strategy("zhixing_b2_quality_suite")

    assert isinstance(strategy.inner, ZhixingB2QualitySuiteStrategy)
    strategy.inner.require_red_layer_uptrend = False
    assert strategy.inner.precompute_signals(
        {"eager": eager, "disaster": disaster},
        [eager_day, disaster_day],
    ) == {"eager": [eager_day], "disaster": [disaster_day]}
    assert strategy.precompute_signals(
        {"eager": eager, "disaster": disaster},
        [eager_day, disaster_day],
    ) == {"disaster": [disaster_day]}


def _with_turnover(df: pd.DataFrame, *, turnover: float, amount: float = 1000.0) -> pd.DataFrame:
    out = df.copy()
    out["turnover_rate"] = turnover
    out["amount"] = amount
    return out


def _amount_frame(days: pd.DatetimeIndex, amounts: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"date": days, "amount": amounts})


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


def _frame_from_closes(
    closes: list[float],
    *,
    platform_start: int | None = None,
    first_bull_idx: int | None = None,
) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    opens = [round(value * 0.999, 4) for value in closes]
    highs = [round(value * 1.004, 4) for value in closes]
    lows = [round(value * 0.996, 4) for value in closes]
    volumes = [10_000.0] * len(closes)
    today = len(closes) - 1
    opens[today] = round(closes[today - 1] * 1.001, 4)
    highs[today] = round(closes[today] * 1.005, 4)
    lows[today] = round(opens[today] - 0.04, 4)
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
