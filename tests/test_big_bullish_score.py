from __future__ import annotations

import numpy as np
import pandas as pd

from conftest import make_kline_df
from mytrading.factors import (
    build_bottom_violent_retest_snapshot,
    build_violent_kline_snapshot,
    score_violent_kline_retest_signal,
)
from mytrading.strategies import BigBullishStrategy


def test_big_bullish_score_rewards_bottom_retest_pattern() -> None:
    frame = _make_bottom_retest_frame()
    without_anchor_volume = frame.copy()
    without_anchor_volume.loc[80, "volume"] = 10_000.0

    scored = score_violent_kline_retest_signal(frame)
    plain = score_violent_kline_retest_signal(without_anchor_volume)

    assert scored > plain + 40.0


def test_bottom_violent_retest_factor_exposes_anchor_context() -> None:
    frame = _make_bottom_retest_frame()

    anchor = build_violent_kline_snapshot(frame, pos=80)
    retest = build_bottom_violent_retest_snapshot(frame)

    assert anchor.passed
    assert retest.passed
    assert retest.anchor_offset == -5
    assert retest.shrink_ratio <= 0.90
    assert retest.low_hold_ratio >= 0.98


def test_big_bullish_strategy_signal_score_is_finite() -> None:
    df = make_kline_df(160, seed=8, trend="up")
    score = BigBullishStrategy().get_signal_score(df)

    assert np.isfinite(score)


def _make_bottom_retest_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=90, freq="D")
    closes = [12.0 - i * 0.025 for i in range(80)]
    closes.append(round(closes[-1] * 1.055, 4))
    closes.extend([round(closes[-1] * x, 4) for x in (0.992, 0.990, 0.993, 0.991)])
    closes.append(round(closes[-1] * 1.046, 4))

    opens = [round(close * 0.998, 4) for close in closes]
    highs = [round(close * 1.006, 4) for close in closes]
    lows = [round(close * 0.994, 4) for close in closes]
    volumes = [10_000.0] * len(closes)

    anchor_idx = 80
    today_idx = len(closes) - 1
    volumes[anchor_idx] = 28_000.0
    for idx in range(anchor_idx + 1, today_idx):
        volumes[idx] = 16_000.0
    volumes[today_idx] = 25_000.0
    opens[anchor_idx] = round(closes[anchor_idx - 1] * 1.001, 4)
    lows[anchor_idx] = round(opens[anchor_idx] * 0.995, 4)
    opens[today_idx] = round(closes[today_idx - 1] * 1.001, 4)
    lows[today_idx] = round(opens[today_idx] * 0.995, 4)

    return pd.DataFrame(
        {
            "date": dates[:len(closes)],
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volumes,
        }
    )
