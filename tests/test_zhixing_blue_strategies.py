"""知行蓝层策略的"红层 ∧ 蓝层"组合行为。"""
from __future__ import annotations

import pandas as pd

from mytrading.strategies import ZhixingB2Strategy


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
