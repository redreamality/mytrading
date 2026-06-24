from __future__ import annotations

import pandas as pd

from conftest import make_kline_df
from mytrading.strategies import BigBullishStrategy


def test_big_bullish_precompute_detects_breakout_day() -> None:
    strategy = BigBullishStrategy()
    df = _make_wiki_breakout_frame()
    signal_day = pd.Timestamp(df["date"].iloc[-1]).date()

    signals = strategy.precompute_signals({"000001": df}, [signal_day])

    assert signals == {"000001": [signal_day]}


def test_big_bullish_precompute_matches_slow_filters() -> None:
    strategy = BigBullishStrategy()
    data = {
        "000001": make_kline_df(160, seed=1, trend="up"),
        "000002": make_kline_df(160, seed=2, trend="down"),
        "000003": _make_wiki_breakout_frame(),
    }
    trading_days = [pd.Timestamp(data["000003"]["date"].iloc[-1]).date()]

    fast = strategy.precompute_signals(data, trading_days) or {}
    slow = _slow_signals(strategy, data, trading_days)

    assert fast == slow


def test_big_bullish_entry_confirmation_waits_for_hold_low_day() -> None:
    strategy = BigBullishStrategy(entry_confirm_days=2, entry_low_buffer=0.98)
    df = _make_confirmed_entry_frame()
    days = [pd.Timestamp(item).date() for item in df["date"].tail(3)]

    signals = strategy.precompute_signals({"000001": df}, days)

    assert signals == {"000001": [days[-1]]}
    assert strategy.select_single(df.iloc[:-1]) is False
    assert strategy.select_single(df) is True


def test_big_bullish_entry_confirmation_rejects_broken_signal_low() -> None:
    strategy = BigBullishStrategy(entry_confirm_days=2, entry_low_buffer=0.98)
    df = _make_confirmed_entry_frame(break_low=True)
    days = [pd.Timestamp(item).date() for item in df["date"].tail(3)]

    signals = strategy.precompute_signals({"000001": df}, days)

    assert signals == {}
    assert strategy.select_single(df) is False


def test_big_bullish_legacy_profile_keeps_event_scanner_mode() -> None:
    strategy = BigBullishStrategy(quality_profile="legacy", close_lt_zxdq_mult=1.2)
    df = _make_breakout_frame()

    assert strategy.select_single(df) is True


def test_big_bullish_wiki_profile_rejects_chasing_breakout() -> None:
    strategy = BigBullishStrategy()
    df = _make_chasing_breakout_frame()
    snapshot = strategy.get_factor_snapshots(df)["bullish_breakout"]

    assert strategy.select_single(df) is False
    assert snapshot["quality"]["j_ok"] is False
    assert snapshot["quality"]["b1_precondition"] is False


def _slow_signals(
    strategy: BigBullishStrategy,
    data: dict[str, pd.DataFrame],
    trading_days: list,
) -> dict[str, list]:
    out: dict[str, list] = {}
    for day in trading_days:
        target = pd.Timestamp(day)
        for code, df in data.items():
            hist = strategy._prepare_history(df[df["date"] <= target])
            if hist.empty:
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


def _make_wiki_breakout_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=140, freq="D")
    closes = list(pd.Series(range(130), dtype=float).mul(8 / 129).add(10))
    closes += [17.8, 17.4, 17.0, 16.6, 16.2, 15.9, 15.7, 15.55, 15.5]
    closes.append(round(closes[-1] * 1.055, 4))
    opens = [close * 0.998 for close in closes]
    highs = [close * 1.006 for close in closes]
    lows = [close * 0.994 for close in closes]
    volumes = [10_000.0] * len(closes)
    highs[100] = 25.0
    volumes[-1] = 60_000.0
    opens[-1] = round(closes[-2] * 1.002, 4)
    lows[-1] = round(opens[-1] * 0.997, 4)
    highs[-1] = round(closes[-1] * 1.003, 4)
    return pd.DataFrame(
        {"date": dates[:len(closes)], "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )


def _make_confirmed_entry_frame(*, break_low: bool = False) -> pd.DataFrame:
    df = _make_wiki_breakout_frame()
    signal = df.iloc[-1]
    signal_low = float(signal["low"])
    low_1 = signal_low * (0.95 if break_low else 0.99)
    extra = pd.DataFrame(
        {
            "date": [pd.Timestamp(signal["date"]) + pd.Timedelta(days=1), pd.Timestamp(signal["date"]) + pd.Timedelta(days=2)],
            "open": [float(signal["close"]) * 0.99, float(signal["close"]) * 0.995],
            "high": [float(signal["close"]) * 1.01, float(signal["close"]) * 1.015],
            "low": [low_1, signal_low * 0.995],
            "close": [float(signal["close"]) * 0.995, float(signal["close"]) * 1.005],
            "volume": [20_000.0, 18_000.0],
        }
    )
    return pd.concat([df, extra], ignore_index=True)


def _make_chasing_breakout_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=140, freq="D")
    closes = list(pd.Series(range(139), dtype=float).mul(7.9 / 138).add(10))
    closes.append(round(closes[-1] * 1.055, 4))
    opens = [close * 0.998 for close in closes]
    highs = [close * 1.006 for close in closes]
    lows = [close * 0.994 for close in closes]
    volumes = [10_000.0] * len(closes)
    highs[100] = 25.0
    volumes[-1] = 60_000.0
    opens[-1] = round(closes[-2] * 1.002, 4)
    lows[-1] = round(opens[-1] * 0.997, 4)
    highs[-1] = round(closes[-1] * 1.003, 4)
    return pd.DataFrame(
        {"date": dates[:len(closes)], "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )
