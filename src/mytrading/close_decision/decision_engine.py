from __future__ import annotations
from datetime import date
import pandas as pd

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.decision_actions import action_order, fill_target_weights
from mytrading.close_decision.decision_actions import skip_action
from mytrading.close_decision.decision_bundle import DecisionBundle
from mytrading.close_decision.entry_allocation import allocate_new_positions
from mytrading.close_decision.model_portfolio import ModelPortfolioState
from mytrading.close_decision.position_evaluator import evaluate_existing_positions
from mytrading.factors import MarketRegimeInput

def build_close_decision(
    *,
    decision_date: date,
    candidates: list[TradeCandidate],
    state_before: ModelPortfolioState,
    data: dict[str, pd.DataFrame],
    max_positions: int,
    default_position_size: float,
    market_regime: MarketRegimeInput | None = None,
) -> tuple[DecisionBundle, ModelPortfolioState]:
    warnings: list[str] = []
    working_state = ModelPortfolioState.from_dict(state_before.to_dict())
    held_candidates = {(candidate.code, candidate.strategy_name): candidate for candidate in candidates}
    actions = evaluate_existing_positions(
        state=working_state,
        held_candidates=held_candidates,
        data=data,
        decision_date=decision_date,
        warnings=warnings,
    )
    eligible = candidates
    if state_before.pricing_basis == "paper_open":
        working_state.pricing_basis = "close_reference"
        exiting = {a.code for a in actions if a.action == "sell"}
        eligible = [c for c in candidates if c.code not in exiting]
        actions.extend(skip_action(c, ["退出优先，当轮不回补。"], reason_key="exit_priority")
                       for c in candidates if c.code in exiting)
    actions.extend(
        allocate_new_positions(
            decision_date=decision_date,
            state=working_state,
            candidates=eligible,
            max_positions=max_positions,
            default_position_size=default_position_size,
            market_regime=market_regime,
        )
    )
    working_state.as_of_date = decision_date.isoformat()
    working_state.previous_state_date = state_before.as_of_date or None
    actions = fill_target_weights(actions, working_state)
    bundle = DecisionBundle(
        decision_date=decision_date.isoformat(),
        plan_for=f"next_session_after_{decision_date.isoformat()}",
        state_input_date=state_before.as_of_date or None,
        market_status={
            "mode": "close",
            "candidate_count": len(candidates),
            "position_count_before": len(state_before.positions),
            "position_count_after": len(working_state.positions),
            "market_regime": None if market_regime is None else market_regime.to_dict(),
        },
        candidates=candidates,
        actions=sorted(actions, key=action_order),
        resulting_state=working_state.to_dict(),
        warnings=warnings,
    )
    return bundle, working_state
