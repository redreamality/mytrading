from __future__ import annotations

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.decision_bundle import DecisionAction
from mytrading.close_decision.model_portfolio import ModelPortfolioState, ModelPosition
from mytrading.close_decision.position_rules import extract_lifecycle_state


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


def hold_action(
    position: ModelPosition,
    reasons: list[str],
    *,
    reason_key: str | None = None,
    decision_layer: str | None = None,
    reason_context: dict | None = None,
) -> DecisionAction:
    return DecisionAction(
        action="hold",
        code=position.code,
        strategy_name=position.strategy_name,
        strategy_alias=position.strategy_alias,
        signal_family=position.signal_family,
        factor_hits=list(position.factor_hits or []),
        factor_snapshots=dict(position.factor_snapshots or {}),
        reason_lines=reasons,
        reason_key=reason_key,
        decision_layer=decision_layer,
        reason_context=reason_context,
        lifecycle_state=extract_lifecycle_state(position.entry_context),
        reference_price=position.current_price,
        shares=position.shares,
        initial_stop_price=position.initial_stop_price,
        exit_plan=list(position.exit_plan),
        legacy_adapter=position.legacy_adapter,
    )


def sell_action(
    position: ModelPosition,
    reasons: list[str],
    *,
    reason_key: str | None = None,
    decision_layer: str | None = None,
    reason_context: dict | None = None,
) -> DecisionAction:
    return DecisionAction(
        action="sell",
        code=position.code,
        strategy_name=position.strategy_name,
        strategy_alias=position.strategy_alias,
        signal_family=position.signal_family,
        factor_hits=list(position.factor_hits or []),
        factor_snapshots=dict(position.factor_snapshots or {}),
        reason_lines=reasons,
        reason_key=reason_key,
        decision_layer=decision_layer,
        reason_context=reason_context,
        lifecycle_state=extract_lifecycle_state(position.entry_context),
        reference_price=position.current_price,
        shares=position.shares,
        initial_stop_price=position.initial_stop_price,
        exit_plan=list(position.exit_plan),
        legacy_adapter=position.legacy_adapter,
    )


def trim_action(
    position: ModelPosition,
    reasons: list[str],
    *,
    sell_ratio: float,
    shares: int,
    reason_key: str | None = None,
    decision_layer: str | None = None,
    reason_context: dict | None = None,
) -> DecisionAction:
    return DecisionAction(
        action="trim",
        code=position.code,
        strategy_name=position.strategy_name,
        strategy_alias=position.strategy_alias,
        signal_family=position.signal_family,
        factor_hits=list(position.factor_hits or []),
        factor_snapshots=dict(position.factor_snapshots or {}),
        reason_lines=reasons,
        reason_key=reason_key,
        decision_layer=decision_layer,
        reason_context=reason_context,
        lifecycle_state=extract_lifecycle_state(position.entry_context),
        reference_price=position.current_price,
        shares=shares,
        sell_ratio=sell_ratio,
        initial_stop_price=position.initial_stop_price,
        exit_plan=list(position.exit_plan),
        legacy_adapter=position.legacy_adapter,
    )


def skip_action(
    candidate: TradeCandidate,
    reasons: list[str],
    *,
    reason_key: str | None = None,
    decision_layer: str | None = None,
    reason_context: dict | None = None,
) -> DecisionAction:
    return DecisionAction(
        action="skip",
        code=candidate.code,
        strategy_name=candidate.strategy_name,
        strategy_alias=candidate.strategy_alias,
        signal_family=candidate.signal_family,
        factor_hits=list(candidate.factor_hits or []),
        factor_snapshots=dict(candidate.factor_snapshots or {}),
        reason_lines=reasons,
        reason_key=reason_key,
        decision_layer=decision_layer,
        reason_context=reason_context,
        lifecycle_state=extract_lifecycle_state(candidate.entry_context),
        reference_price=candidate.close_price,
        initial_stop_price=candidate.initial_stop_price,
        exit_plan=list(candidate.exit_plan),
        legacy_adapter=candidate.legacy_adapter,
    )


def action_order(action: DecisionAction) -> tuple[int, str, str]:
    order = {"sell": 0, "trim": 1, "hold": 2, "buy": 3, "skip": 4}
    return order.get(action.action, 9), action.code, action.strategy_name
