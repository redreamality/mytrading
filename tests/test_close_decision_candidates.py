from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from mytrading.close_decision import build_candidates_for_strategies
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.bbi_kdj import BBIKDJStrategy


class LegacyStrategy(StrategyBase):
    name = "legacy_candidate"
    description = "旧策略：仅返回股票代码"

    def _validate_params(self) -> None:
        pass

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return bool(hist["close"].iloc[-1] > hist["close"].iloc[-2])


def test_legacy_strategy_is_wrapped_into_structured_candidate() -> None:
    strategy = LegacyStrategy()
    decision_date = date(2024, 1, 5)
    frame = pd.DataFrame(
        {
            "date": [decision_date - timedelta(days=1), decision_date],
            "open": [10.0, 10.2],
            "high": [10.3, 10.8],
            "low": [9.9, 10.1],
            "close": [10.1, 10.6],
            "volume": [1000, 1200],
        }
    )

    candidates = build_candidates_for_strategies(
        strategies=[strategy],
        decision_date=decision_date,
        data={"000001": frame},
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.code == "000001"
    assert candidate.legacy_adapter is True
    assert candidate.initial_stop_price == 10.1
    assert candidate.profile["target_weight"] == 0.2
    assert candidate.factor_hits == []
    assert candidate.factor_snapshots == {}
    assert candidate.rationale == [strategy.description]


def test_bbi_kdj_exposes_native_signal_metadata() -> None:
    strategy = BBIKDJStrategy()
    frame = _stable_lady_frame()

    assert strategy.supports_structured_signals() is True
    assert len(strategy.get_signal_rationale(frame)) == 4
    assert isinstance(strategy.get_signal_score(frame), float)
    assert strategy.get_factor_hits(frame) == [
        "B1_SETUP",
        "BBI_FLAT_OR_UP",
        "KDJ_J_LE_13",
        "PRICE_NEAR_BBI",
        "REWARD_RISK_OK",
        "DIF_POSITIVE_SCORE",
    ]
    assert "b1_setup" in strategy.get_factor_snapshots(frame)
    assert strategy.get_trade_profile()["target_weight"] == 0.2
    assert strategy.get_trade_profile()["signal_family"] == "B1"
    assert len(strategy.get_exit_plan()) == 4


def _stable_lady_frame() -> pd.DataFrame:
    start = date(2024, 1, 1)
    closes = [10 + index * 0.07 for index in range(83)]
    for _ in range(7):
        closes.append(closes[-1] - 0.05)
    highs = [value + 0.2 for value in closes]
    highs[40] = closes[-1] + 3.0
    return pd.DataFrame(
        {
            "date": [start + timedelta(days=index) for index in range(90)],
            "open": [value + 0.03 for value in closes],
            "high": highs,
            "low": [value - 0.2 for value in closes],
            "close": closes,
            "volume": [1000 + index * 10 for index in range(90)],
        }
    )
