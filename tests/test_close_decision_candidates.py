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
    start = date(2024, 1, 1)
    frame = pd.DataFrame(
        {
            "date": [start + timedelta(days=index) for index in range(90)],
            "open": [10 + index * 0.03 for index in range(90)],
            "high": [10.3 + index * 0.03 for index in range(90)],
            "low": [9.8 + index * 0.03 for index in range(90)],
            "close": [10.1 + index * 0.03 for index in range(90)],
            "volume": [1000 + index * 10 for index in range(90)],
        }
    )

    assert strategy.supports_structured_signals() is True
    assert len(strategy.get_signal_rationale(frame)) == 3
    assert isinstance(strategy.get_signal_score(frame), float)
    assert strategy.get_factor_hits(frame) == ["B1_SETUP", "BBI_UPTREND", "KDJ_OVERSOLD", "DIF_POSITIVE"]
    assert "b1_setup" in strategy.get_factor_snapshots(frame)
    assert strategy.get_trade_profile()["target_weight"] == 0.2
    assert strategy.get_trade_profile()["signal_family"] == "B1"
    assert len(strategy.get_exit_plan()) == 3
