from __future__ import annotations

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.decision_bundle import DecisionAction
from mytrading.close_decision.model_portfolio import ModelPortfolioState, ModelPosition


def fill_target_weights(
    actions: list[DecisionAction],
    state: ModelPortfolioState,
) -> list[DecisionAction]:
    equity = state.total_equity
    weights = {
        position.code: (position.market_value / equity if equity > 0 else 0.0)
        for position in state.positions
    }
    for action in actions:
        action.target_weight = 0.0 if action.action == "sell" else weights.get(action.code, 0.0)
    return actions


def hold_action(position: ModelPosition, reasons: list[str]) -> DecisionAction:
    return DecisionAction(
        action="hold",
        code=position.code,
        strategy_name=position.strategy_name,
        strategy_alias=position.strategy_alias,
        reason_lines=reasons,
        reference_price=position.current_price,
        shares=position.shares,
        initial_stop_price=position.initial_stop_price,
        exit_plan=list(position.exit_plan),
        legacy_adapter=position.legacy_adapter,
    )


def sell_action(position: ModelPosition, reasons: list[str]) -> DecisionAction:
    return DecisionAction(
        action="sell",
        code=position.code,
        strategy_name=position.strategy_name,
        strategy_alias=position.strategy_alias,
        reason_lines=reasons,
        reference_price=position.current_price,
        shares=position.shares,
        initial_stop_price=position.initial_stop_price,
        exit_plan=list(position.exit_plan),
        legacy_adapter=position.legacy_adapter,
    )


def skip_action(candidate: TradeCandidate, reasons: list[str]) -> DecisionAction:
    return DecisionAction(
        action="skip",
        code=candidate.code,
        strategy_name=candidate.strategy_name,
        strategy_alias=candidate.strategy_alias,
        reason_lines=reasons,
        reference_price=candidate.close_price,
        initial_stop_price=candidate.initial_stop_price,
        exit_plan=list(candidate.exit_plan),
        legacy_adapter=candidate.legacy_adapter,
    )


def action_order(action: DecisionAction) -> tuple[int, str, str]:
    order = {"sell": 0, "hold": 1, "buy": 2, "skip": 3}
    return order.get(action.action, 9), action.code, action.strategy_name
