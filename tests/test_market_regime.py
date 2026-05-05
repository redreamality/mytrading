from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.decision_engine import build_close_decision
from mytrading.close_decision.model_portfolio import ModelPortfolioState
from mytrading.factors import build_market_regime_input, market_regime_from_payload


def test_market_regime_from_payload_defaults_bear_to_no_new_entries() -> None:
    regime = market_regime_from_payload({"label": "bear", "source": "file"})

    assert regime.label == "bear"
    assert regime.allow_new_entries is False


def test_close_decision_blocks_new_positions_in_bear_regime() -> None:
    candidate = TradeCandidate(
        code="000001",
        signal_date="2024-01-03",
        strategy_name="demo",
        strategy_alias="演示策略",
        strategy_params={},
        close_price=10.0,
        score=5.0,
        rationale=["候选命中。"],
        entry_context={"entry_low": 9.8},
        initial_stop_price=9.8,
        initial_stop_source="entry_context_low",
        exit_plan=["跌破止损离场。"],
        profile={"target_weight": 0.2},
    )
    bundle, next_state = build_close_decision(
        decision_date=date(2024, 1, 3),
        candidates=[candidate],
        state_before=ModelPortfolioState(as_of_date="", initial_capital=100000.0, cash=100000.0),
        data={"000001": _frame(date(2024, 1, 3), 10.0)},
        max_positions=5,
        default_position_size=0.2,
        market_regime=build_market_regime_input(label="bear", source="test"),
    )

    assert bundle.actions[0].action == "skip"
    assert bundle.actions[0].reason_key == "market_regime_blocked"
    assert bundle.actions[0].decision_layer == "red"
    assert "禁止新增仓位" in bundle.actions[0].reason_lines[0]
    assert next_state.positions == []


def _frame(decision_date: date, close_price: float) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": [decision_date],
            "open": [close_price],
            "high": [close_price],
            "low": [close_price],
            "close": [close_price],
            "volume": [1000.0],
        }
    )
