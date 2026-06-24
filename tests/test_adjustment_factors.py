from __future__ import annotations

import pandas as pd

from mytrading.market_data.adjustment_factors import (
    apply_adjustment_factors,
    build_adjustment_factors,
)
from mytrading.market_data.corporate_actions import normalize_mootdx_xdxr


def test_build_adjustment_factors_handles_bonus_share_event() -> None:
    raw = pd.DataFrame(
        {
            "date": ["2020-01-01", "2020-01-02"],
            "open": [10.0, 5.0],
            "high": [10.0, 5.0],
            "low": [10.0, 5.0],
            "close": [10.0, 5.0],
            "volume": [100, 200],
        }
    )
    actions = pd.DataFrame(
        {
            "date": ["2020-01-02"],
            "cash_dividend": [0.0],
            "bonus_ratio": [1.0],
            "rights_ratio": [0.0],
            "rights_price": [0.0],
        }
    )

    factors = build_adjustment_factors(raw, actions)
    qfq = apply_adjustment_factors(raw, factors, adjust="qfq")
    hfq = apply_adjustment_factors(raw, factors, adjust="hfq")

    assert factors["hfq_factor"].round(4).tolist() == [1.0, 2.0]
    assert factors["qfq_factor"].round(4).tolist() == [0.5, 1.0]
    assert qfq["close"].round(4).tolist() == [5.0, 5.0]
    assert hfq["close"].round(4).tolist() == [10.0, 10.0]


def test_build_adjustment_factors_handles_cash_dividend_event() -> None:
    raw = pd.DataFrame(
        {
            "date": ["2020-01-01", "2020-01-02"],
            "open": [10.0, 9.0],
            "high": [10.0, 9.0],
            "low": [10.0, 9.0],
            "close": [10.0, 9.0],
            "volume": [100, 100],
        }
    )
    actions = pd.DataFrame(
        {
            "date": ["2020-01-02"],
            "cash_dividend": [1.0],
            "bonus_ratio": [0.0],
            "rights_ratio": [0.0],
            "rights_price": [0.0],
        }
    )

    factors = build_adjustment_factors(raw, actions)
    qfq = apply_adjustment_factors(raw, factors, adjust="qfq")
    hfq = apply_adjustment_factors(raw, factors, adjust="hfq")

    assert factors["hfq_factor"].round(4).tolist() == [1.0, 1.1111]
    assert factors["qfq_factor"].round(4).tolist() == [0.9, 1.0]
    assert qfq["close"].round(4).tolist() == [9.0, 9.0]
    assert hfq["close"].round(4).tolist() == [10.0, 10.0]


def test_normalize_mootdx_xdxr_converts_per_ten_values() -> None:
    raw = pd.DataFrame(
        {
            "year": [2020],
            "month": [1],
            "day": [2],
            "category": [1],
            "fenhong": [5.0],
            "songzhuangu": [10.0],
            "peigu": [2.0],
            "peigujia": [4.5],
        }
    )

    actions = normalize_mootdx_xdxr(raw)

    assert actions.iloc[0]["cash_dividend"] == 0.5
    assert actions.iloc[0]["bonus_ratio"] == 1.0
    assert actions.iloc[0]["rights_ratio"] == 0.2
    assert actions.iloc[0]["rights_price"] == 4.5
