from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.decision_engine import build_close_decision
from mytrading.close_decision.model_portfolio import (
    ModelPortfolioState,
    ModelPosition,
    load_state_before,
    save_state,
)
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register


@register("test_decision_strategy")
class CloseDecisionStrategy(StrategyBase):
    description = "测试策略：用于日终决策"

    def _validate_params(self) -> None:
        pass

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return False

    def get_stop_loss(self):
        return None


def test_close_decision_updates_hold_and_buy_actions() -> None:
    decision_date = date(2024, 1, 3)
    state = ModelPortfolioState(
        as_of_date="2024-01-02",
        initial_capital=100000.0,
        cash=60000.0,
        positions=[
            ModelPosition(
                code="000001",
                strategy_name="test_decision_strategy",
                strategy_alias="测试策略",
                strategy_params={},
                entry_date="2024-01-02",
                entry_price=10.0,
                shares=1000,
                current_price=10.0,
                entry_context={"entry_low": 9.5},
                initial_stop_price=9.5,
                initial_stop_source="entry_context_low",
                exit_plan=["继续持有直到卖出信号出现。"],
                profile={"target_weight": 0.2},
                rationale=["昨日信号有效。"],
            )
        ],
    )
    candidate = TradeCandidate(
        code="000002",
        signal_date=decision_date.isoformat(),
        strategy_name="test_decision_strategy",
        strategy_alias="测试策略",
        strategy_params={},
        close_price=20.0,
        score=8.0,
        rationale=["新信号排名靠前。"],
        entry_context={"entry_low": 19.0},
        initial_stop_price=19.0,
        initial_stop_source="entry_context_low",
        exit_plan=["初始止损设在信号日低点。"],
        profile={"target_weight": 0.2},
    )
    data = {
        "000001": _frame(decision_date, 10.5),
        "000002": _frame(decision_date, 20.0),
    }

    bundle, next_state = build_close_decision(
        decision_date=decision_date,
        candidates=[candidate],
        state_before=state,
        data=data,
        max_positions=5,
        default_position_size=0.2,
    )

    actions = {action.code: action.action for action in bundle.actions}
    assert actions["000001"] == "hold"
    assert actions["000002"] == "buy"
    assert len(next_state.positions) == 2
    assert next_state.cash == 46000.0


def test_close_decision_sells_when_price_breaks_stop() -> None:
    decision_date = date(2024, 1, 3)
    state = ModelPortfolioState(
        as_of_date="2024-01-02",
        initial_capital=100000.0,
        cash=50000.0,
        positions=[
            ModelPosition(
                code="000001",
                strategy_name="test_decision_strategy",
                strategy_alias="测试策略",
                strategy_params={},
                entry_date="2024-01-02",
                entry_price=10.0,
                shares=1000,
                current_price=10.0,
                entry_context={"entry_low": 9.0},
                initial_stop_price=9.0,
                initial_stop_source="entry_context_low",
                exit_plan=["跌破初始止损离场。"],
                profile={"target_weight": 0.2},
                rationale=["昨日信号有效。"],
            )
        ],
    )

    bundle, next_state = build_close_decision(
        decision_date=decision_date,
        candidates=[],
        state_before=state,
        data={"000001": _frame(decision_date, 8.8)},
        max_positions=5,
        default_position_size=0.2,
    )

    assert bundle.actions[0].action == "sell"
    assert next_state.positions == []
    assert next_state.cash == 58800.0


def test_load_state_before_ignores_same_day_snapshot(tmp_path) -> None:
    root = tmp_path / "portfolio"
    previous = ModelPortfolioState(as_of_date="2024-01-02", initial_capital=100000.0, cash=100000.0)
    same_day = ModelPortfolioState(as_of_date="2024-01-03", initial_capital=100000.0, cash=90000.0)

    save_state(root, previous)
    save_state(root, same_day)

    loaded = load_state_before(root, date(2024, 1, 3), 100000.0)

    assert loaded.as_of_date == "2024-01-02"
    assert loaded.cash == 100000.0


def _frame(decision_date: date, close_price: float) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": [decision_date - timedelta(days=1), decision_date],
            "open": [close_price, close_price],
            "high": [close_price, close_price],
            "low": [close_price, close_price],
            "close": [close_price, close_price],
            "volume": [1000, 1000],
        }
    )
