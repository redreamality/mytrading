from __future__ import annotations

import pandas as pd

from conftest import make_kline_df
from mytrading.strategies import BigBullishStrategy


def test_big_bullish_precompute_detects_breakout_day() -> None:
    strategy = BigBullishStrategy(close_lt_zxdq_mult=1.2)
    df = _make_breakout_frame()
    signal_day = pd.Timestamp(df["date"].iloc[-1]).date()

    signals = strategy.precompute_signals({"000001": df}, [signal_day])

    assert signals == {"000001": [signal_day]}


def test_big_bullish_precompute_matches_slow_filters() -> None:
    strategy = BigBullishStrategy(close_lt_zxdq_mult=1.2)
    data = {
        "000001": make_kline_df(160, seed=1, trend="up"),
        "000002": make_kline_df(160, seed=2, trend="down"),
        "000003": _make_breakout_frame(),
    }
    trading_days = [
        d.date()
        for d in pd.date_range("2024-01-15", "2024-01-30", freq="B")
    ]

    fast = strategy.precompute_signals(data, trading_days) or {}
    slow = _slow_signals(strategy, data, trading_days)

    assert fast == slow


def _slow_signals(
    strategy: BigBullishStrategy,
    data: dict[str, pd.DataFrame],
    trading_days: list,
) -> dict[str, list]:
    out: dict[str, list] = {}
    need_len = max(strategy.min_history, strategy.vol_lookback_n + 2)
    for day in trading_days:
        target = pd.Timestamp(day)
        for code, df in data.items():
            hist = df[df["date"] <= target].tail(need_len)
            if len(hist) < need_len:
                continue
            if strategy._passes_filters(hist):
                out.setdefault(code, []).append(day)
    return out


def _make_breakout_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=30, freq="D")
    closes = [10.0 + index * 0.05 for index in range(29)] + [11.90]
    opens = [close - 0.05 for close in closes]
    highs = [close + 0.08 for close in closes]
    lows = [close - 0.10 for close in closes]
    volumes = [10_000.0] * 29 + [35_000.0]
    opens[-1] = 11.20
    highs[-1] = 11.95
    lows[-1] = 11.15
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
