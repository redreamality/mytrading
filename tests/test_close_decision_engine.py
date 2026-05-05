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


def test_close_decision_supports_trim_action() -> None:
    decision_date = date(2024, 1, 3)
    state = ModelPortfolioState(
        as_of_date="2024-01-02",
        initial_capital=100000.0,
        cash=40000.0,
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
                exit_plan=["先减仓后观察。"],
                profile={"target_weight": 0.2},
                rationale=["昨日信号有效。"],
            )
        ],
    )

    class TrimDecisionStrategy(CloseDecisionStrategy):
        name = "trim_decision_strategy"

        def get_sell_signal(self, position, current_bar, history):
            return True, "放飞减仓", 0.5

    register("trim_decision_strategy")(TrimDecisionStrategy)
    state.positions[0].strategy_name = "trim_decision_strategy"

    bundle, next_state = build_close_decision(
        decision_date=decision_date,
        candidates=[],
        state_before=state,
        data={"000001": _frame(decision_date, 12.0)},
        max_positions=5,
        default_position_size=0.2,
    )

    assert bundle.actions[0].action == "trim"
    assert bundle.actions[0].shares == 500
    assert bundle.actions[0].sell_ratio == 0.5
    assert next_state.positions[0].shares == 500
    assert next_state.cash == 46000.0


def test_close_decision_applies_zhixing_no_rise_lifecycle() -> None:
    decision_date = date(2024, 1, 5)
    state = ModelPortfolioState(
        as_of_date="2024-01-04",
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
                entry_context={
                    "entry_low": 9.8,
                    "signal_family": "B2",
                    "use_zhixing_lifecycle": True,
                    "patience_days": 2,
                    "no_rise_action": "trim",
                    "no_rise_trim_ratio": 0.5,
                },
                initial_stop_price=9.8,
                initial_stop_source="entry_context_low",
                exit_plan=["没涨先减仓。"],
                profile={"target_weight": 0.2},
                rationale=["昨日信号有效。"],
                signal_family="B2",
            )
        ],
    )

    bundle, next_state = build_close_decision(
        decision_date=decision_date,
        candidates=[],
        state_before=state,
        data={"000001": _range_frame(decision_date)},
        max_positions=5,
        default_position_size=0.2,
    )

    assert bundle.actions[0].action == "trim"
    assert bundle.actions[0].reason_key == "no_rise_trim"
    assert bundle.actions[0].decision_layer == "yellow"
    assert bundle.actions[0].lifecycle_state["signal_family"] == "B2"
    assert next_state.positions[0].shares == 500


def test_close_decision_outputs_factor_hits_and_lifecycle_state() -> None:
    decision_date = date(2024, 1, 3)
    state = ModelPortfolioState(
        as_of_date="2024-01-02",
        initial_capital=100000.0,
        cash=100000.0,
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
        entry_context={
            "entry_low": 19.0,
            "signal_family": "B2",
            "use_zhixing_lifecycle": True,
            "patience_days": 2,
        },
        initial_stop_price=19.0,
        initial_stop_source="entry_context_low",
        exit_plan=["初始止损设在信号日低点。"],
        profile={"target_weight": 0.2, "signal_family": "B2"},
        signal_family="B2",
        factor_hits=["B2_CONFIRMATION", "VOLUME_CONFIRM"],
    )

    bundle, next_state = build_close_decision(
        decision_date=decision_date,
        candidates=[candidate],
        state_before=state,
        data={"000002": _frame(decision_date, 20.0)},
        max_positions=5,
        default_position_size=0.2,
    )

    assert bundle.actions[0].factor_hits == ["B2_CONFIRMATION", "VOLUME_CONFIRM"]
    assert bundle.actions[0].factor_snapshots == {}
    assert bundle.actions[0].lifecycle_state["signal_family"] == "B2"
    assert next_state.to_dict()["positions"][0]["factor_hits"] == ["B2_CONFIRMATION", "VOLUME_CONFIRM"]


def test_close_decision_applies_release_profit_lifecycle() -> None:
    decision_date = date(2024, 1, 6)
    state = ModelPortfolioState(
        as_of_date="2024-01-05",
        initial_capital=100000.0,
        cash=50000.0,
        positions=[
            ModelPosition(
                code="000003",
                strategy_name="test_decision_strategy",
                strategy_alias="测试策略",
                strategy_params={},
                entry_date="2024-01-02",
                entry_price=10.0,
                shares=1000,
                current_price=10.0,
                entry_context={
                    "signal_family": "B1",
                    "use_zhixing_lifecycle": True,
                    "patience_days": 3,
                    "fly_activate_profit": 0.05,
                    "fly_pullback_pct": 0.03,
                    "fly_trim_ratio": 0.5,
                },
                initial_stop_price=9.6,
                initial_stop_source="entry_context_low",
                exit_plan=["放飞后再看白黄线。"],
                profile={"target_weight": 0.2},
                rationale=["昨日信号有效。"],
                signal_family="B1",
            )
        ],
    )

    bundle, next_state = build_close_decision(
        decision_date=decision_date,
        candidates=[],
        state_before=state,
        data={"000003": _release_profit_frame(decision_date)},
        max_positions=5,
        default_position_size=0.2,
    )

    assert bundle.actions[0].action == "trim"
    assert bundle.actions[0].reason_key == "release_profit_trim"
    assert next_state.positions[0].entry_context["release_profit_done"] is True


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


def _range_frame(decision_date: date) -> pd.DataFrame:
    dates = [decision_date - timedelta(days=3), decision_date - timedelta(days=2), decision_date - timedelta(days=1), decision_date]
    return pd.DataFrame(
        {
            "date": dates,
            "open": [10.0, 10.0, 10.0, 10.0],
            "high": [10.05, 10.05, 10.04, 10.05],
            "low": [9.96, 9.96, 9.97, 9.96],
            "close": [10.00, 10.03, 9.99, 10.02],
            "volume": [1000.0] * 4,
        }
    )


def _release_profit_frame(decision_date: date) -> pd.DataFrame:
    dates = [decision_date - timedelta(days=4), decision_date - timedelta(days=3), decision_date - timedelta(days=2), decision_date - timedelta(days=1), decision_date]
    return pd.DataFrame(
        {
            "date": dates,
            "open": [10.0, 10.5, 10.7, 10.9, 10.8],
            "high": [10.1, 10.9, 11.2, 11.1, 10.9],
            "low": [9.9, 10.4, 10.6, 10.7, 10.5],
            "close": [10.0, 10.8, 11.0, 10.9, 10.6],
            "volume": [1000.0] * 5,
        }
    )
