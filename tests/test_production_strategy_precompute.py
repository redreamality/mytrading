from __future__ import annotations

import pandas as pd
import pytest

from conftest import make_kline_df
from mytrading.strategies import (
    BBIShortLongStrategy,
    BreakoutVolumeStrategy,
    ZhixingB3BasicStrategy,
    ZhixingPullTicketStrategy,
)


@pytest.mark.parametrize(
    "strategy",
    [
        BreakoutVolumeStrategy(),
        BBIShortLongStrategy(),
        ZhixingB3BasicStrategy(),
        ZhixingPullTicketStrategy(),
    ],
)
def test_production_precompute_matches_select(strategy) -> None:
    data = {
        "000001": make_kline_df(180, seed=1, trend="up"),
        "000002": make_kline_df(180, seed=2, trend="down"),
        "000003": make_kline_df(180, seed=3, trend="random"),
    }
    trading_days = [day.date() for day in pd.date_range("2024-06-03", periods=8, freq="B")]

    fast = strategy.precompute_signals(data, trading_days)

    assert isinstance(fast, dict)
    slow: dict[str, list] = {}
    for day in trading_days:
        for code in strategy.select(pd.Timestamp(day), data):
            slow.setdefault(code, []).append(day)
    assert {code: sorted(days) for code, days in fast.items()} == {
        code: sorted(days) for code, days in slow.items()
    }
