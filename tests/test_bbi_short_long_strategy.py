from __future__ import annotations

import numpy as np
import pandas as pd

from conftest import make_kline_df
from mytrading.strategies import BBIShortLongStrategy


def test_bbi_short_long_instantiation() -> None:
    strategy = BBIShortLongStrategy()

    assert strategy.name == "bbi_short_long"


def test_bbi_short_long_select_single_returns_bool() -> None:
    strategy = BBIShortLongStrategy()
    df = make_kline_df(200)

    result = strategy.select_single(df)

    assert isinstance(result, bool)


def test_bbi_short_long_passes_filters_on_v_recover_pattern() -> None:
    df = _fabricate_hit_kline()
    strategy = BBIShortLongStrategy()

    assert bool(strategy._passes_filters(df)) is True


def test_bbi_short_long_rejects_bbi_downtrend() -> None:
    df = _fabricate_hit_kline()
    df.loc[df.index[: len(df) - 3], "close"] = np.linspace(140.0, 110.0, len(df) - 3)
    strategy = BBIShortLongStrategy()

    assert bool(strategy._passes_filters(df)) is False


def test_bbi_short_long_rejects_when_dif_negative() -> None:
    df = _fabricate_hit_kline()
    df.loc[df.index[: len(df) - 3], "close"] = np.linspace(180.0, 130.0, len(df) - 3)
    strategy = BBIShortLongStrategy()

    assert bool(strategy._passes_filters(df)) is False


def test_bbi_short_long_stop_loss_uses_max_days_5() -> None:
    from mytrading.stoploss import CompositeStopLoss, TimeStopLoss

    stop_loss = BBIShortLongStrategy().get_stop_loss()

    assert isinstance(stop_loss, CompositeStopLoss)
    time_conds = [c for c in stop_loss.conditions if isinstance(c, TimeStopLoss)]
    assert len(time_conds) == 1
    assert time_conds[0].max_days == 5


def test_bbi_short_long_precompute_matches_passes_filters() -> None:
    df = _fabricate_hit_kline(n=100)
    strategy = BBIShortLongStrategy()
    all_days = sorted(d.date() for d in pd.to_datetime(df["date"]))

    fast = strategy.precompute_signals({"X": df}, all_days)
    slow_hits: list = []
    for idx in range(len(df)):
        hist = strategy._prepare_history(df.iloc[: idx + 1])
        if strategy._passes_filters(hist):
            slow_hits.append(all_days[idx])

    assert sorted(fast.get("X", [])) == slow_hits


def _fabricate_hit_kline(n: int = 80) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    close = np.linspace(100.0, 130.0, n)
    low = close - 0.5
    high = close + 0.5
    open_ = close - 0.1
    low[n - 15] = 60.0
    close[n - 3], low[n - 3], high[n - 3], open_[n - 3] = 131.0, 130.0, 132.0, 130.5
    close[n - 2], low[n - 2], high[n - 2], open_[n - 2] = 121.0, 118.0, 130.0, 129.0
    close[n - 1], low[n - 1], high[n - 1], open_[n - 1] = 132.0, 130.0, 133.0, 121.5
    return pd.DataFrame(
        {
            "date": dates,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": np.full(n, 10000.0),
        }
    )
