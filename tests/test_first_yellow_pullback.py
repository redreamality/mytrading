from __future__ import annotations

import pandas as pd

from mytrading.factors import (
    build_first_yellow_pullback_snapshot,
    scan_first_yellow_pullback_positions,
)
from mytrading.strategies import get_strategy


def test_first_yellow_pullback_hits_when_first_touch_reclaims_next_day() -> None:
    hist = _established_uptrend_frame()

    snapshot = build_first_yellow_pullback_snapshot(hist)

    assert snapshot.passed is True
    assert snapshot.weak_anchor_offset == -26
    assert snapshot.white_above_days == 26
    assert snapshot.touch_start_offset == -1
    assert snapshot.reclaim_days == 1


def test_first_yellow_pullback_does_not_repeat_in_same_uptrend() -> None:
    hist = _established_uptrend_frame()
    later_days = pd.date_range(hist["date"].iloc[-1] + pd.Timedelta(days=1), periods=3, freq="B")
    later = pd.DataFrame(
        {
            "date": later_days,
            "open": [10.4, 10.4, 10.2],
            "high": [10.6, 10.6, 10.5],
            "low": [10.2, 10.2, 9.9],
            "close": [10.4, 10.4, 10.2],
            "volume": [1000.0] * 3,
            "amount": [10000.0] * 3,
            "zx_white": [10.5] * 3,
            "zx_yellow": [10.0] * 3,
        }
    )

    snapshot = build_first_yellow_pullback_snapshot(pd.concat([hist, later], ignore_index=True))

    assert snapshot.passed is False
    assert snapshot.touch_start_offset == -4


def test_first_yellow_pullback_rejects_recent_white_yellow_cross() -> None:
    hist = _established_uptrend_frame()
    hist.loc[hist.index[-6], "zx_white"] = 9.9

    snapshot = build_first_yellow_pullback_snapshot(hist)

    assert snapshot.passed is False
    assert snapshot.white_above_days == 5


def test_first_yellow_pullback_waits_for_close_to_reclaim_yellow() -> None:
    hist = _established_uptrend_frame()
    hist.loc[hist.index[-1], ["low", "close"]] = [9.8, 9.9]

    snapshot = build_first_yellow_pullback_snapshot(hist)

    assert snapshot.passed is False
    assert snapshot.touch_start_offset == -1
    assert snapshot.reclaim_days == 1


def test_first_yellow_pullback_rejects_when_white_returns_to_yellow() -> None:
    hist = _established_uptrend_frame()
    hist.loc[hist.index[-1], "zx_white"] = 10.0

    snapshot = build_first_yellow_pullback_snapshot(hist)

    assert snapshot.passed is False


def test_first_yellow_pullback_scan_emits_only_first_reclaim() -> None:
    hist = _established_uptrend_frame()
    later = hist.tail(3).copy()
    later["date"] = pd.date_range(hist["date"].iloc[-1] + pd.Timedelta(days=1), periods=3, freq="B")
    later["low"] = [10.2, 9.8, 10.1]
    later["close"] = [10.4, 9.9, 10.2]

    hits = scan_first_yellow_pullback_positions(pd.concat([hist, later], ignore_index=True))

    assert hits == [len(hist) - 1]


def test_first_yellow_pullback_quality_rejects_slow_or_deep_reclaim() -> None:
    hist = _established_uptrend_frame()
    deep = hist.copy()
    deep.loc[deep.index[-2], "low"] = 9.0

    slow = build_first_yellow_pullback_snapshot(hist, max_reclaim_days=0)
    breached = build_first_yellow_pullback_snapshot(deep, max_touch_breach_pct=0.03)

    assert slow.passed is False
    assert slow.reclaim_days == 1
    assert breached.passed is False
    assert breached.touch_breach_pct < -0.03


def test_first_yellow_pullback_can_require_non_declining_yellow_line() -> None:
    hist = _established_uptrend_frame()
    hist.loc[hist.index[-6] :, "zx_yellow"] = [10.0, 9.98, 9.96, 9.94, 9.92, 9.9]

    snapshot = build_first_yellow_pullback_snapshot(
        hist,
        yellow_slope_days=5,
        min_yellow_slope_pct=0.0,
    )
    hits = scan_first_yellow_pullback_positions(
        hist,
        yellow_slope_days=5,
        min_yellow_slope_pct=0.0,
    )

    assert snapshot.passed is False
    assert snapshot.yellow_slope_pct < 0
    assert hits == []


def test_first_yellow_pullback_strategy_selects_approved_structure() -> None:
    strategy = get_strategy("zhixing_first_yellow_pullback")

    assert strategy.select_single(_established_uptrend_frame()) is True
    assert strategy.get_factor_hits(_established_uptrend_frame()) == [
        "FIRST_YELLOW_PULLBACK",
        "WHITE_ABOVE_YELLOW",
        "FIRST_YELLOW_RECLAIM",
        "ZX_WHITE_ABOVE_YELLOW",
        "CLOSE_ABOVE_ZX_YELLOW",
    ]


def test_first_yellow_pullback_precompute_matches_daily_selection() -> None:
    hist = _established_uptrend_frame()
    strategy = get_strategy("zhixing_first_yellow_pullback")
    days = pd.to_datetime(hist["date"]).dt.date.tolist()
    expected = [
        day
        for idx, day in enumerate(days)
        if strategy.select_single(hist.iloc[: idx + 1])
    ]

    signals = strategy.precompute_signals({"600183": hist}, days)

    assert signals == {"600183": expected}
    assert expected == [days[-1]]


def test_first_yellow_pullback_precompute_rejects_nontradable_reclaim() -> None:
    hist = _established_uptrend_frame()
    hist.loc[hist.index[-1], ["volume", "amount"]] = [0.0, 0.0]
    strategy = get_strategy("zhixing_first_yellow_pullback")
    day = pd.Timestamp(hist["date"].iloc[-1]).date()

    assert strategy.select_single(hist) is False
    assert strategy.precompute_signals({"600183": hist}, [day]) == {}


def _established_uptrend_frame() -> pd.DataFrame:
    days = pd.date_range("2026-06-01", periods=27, freq="B")
    yellow = [10.0] * len(days)
    white = [9.9] + [10.5] * (len(days) - 1)
    close = [10.4] * len(days)
    low = [10.2] * len(days)
    close[-2], low[-2] = 9.8, 9.7
    close[-1], low[-1] = 10.2, 10.1
    return pd.DataFrame(
        {
            "date": days,
            "open": close,
            "high": [value + 0.2 for value in close],
            "low": low,
            "close": close,
            "volume": [1000.0] * len(days),
            "amount": [10000.0] * len(days),
            "zx_white": white,
            "zx_yellow": yellow,
        }
    )
