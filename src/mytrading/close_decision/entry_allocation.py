from __future__ import annotations

from datetime import date

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.decision_actions import skip_action
from mytrading.close_decision.decision_bundle import DecisionAction
from mytrading.close_decision.model_portfolio import ModelPortfolioState, ModelPosition
from mytrading.close_decision.position_rules import extract_lifecycle_state
from mytrading.factors import MarketRegimeInput


def allocate_new_positions(
    *,
    decision_date: date,
    state: ModelPortfolioState,
    candidates: list[TradeCandidate],
    max_positions: int,
    default_position_size: float,
    market_regime: MarketRegimeInput | None,
) -> list[DecisionAction]:
    actions: list[DecisionAction] = []
    occupied_codes = {position.code for position in state.positions}
    for candidate in candidates:
        if candidate.code in occupied_codes:
            continue
        red_block = _red_block_action(candidate, market_regime)
        if red_block is not None:
            actions.append(red_block)
            continue
        if len(state.positions) >= max_positions:
            actions.append(skip_action(candidate, ["达到最大持仓数，跳过新开仓。"], reason_key="max_positions"))
            continue
        budget = _entry_budget(state, candidate, default_position_size, market_regime)
        if budget is None:
            actions.append(
                skip_action(
                    candidate,
                    [f"红色层仓位上限 {market_regime.max_exposure:.0%} 已用尽，跳过新开仓。"],
                    reason_key="market_regime_exposure_cap",
                    decision_layer="red",
                    reason_context={"max_exposure": market_regime.max_exposure},
                )
            )
            continue
        shares = int(budget / candidate.close_price / 100) * 100
        if shares <= 0:
            actions.append(skip_action(candidate, ["可用现金不足以按整手建仓。"], reason_key="insufficient_cash"))
            continue
        state.cash -= shares * candidate.close_price
        state.positions.append(ModelPosition.from_candidate(candidate, shares=shares, entry_date=decision_date))
        occupied_codes.add(candidate.code)
        actions.append(
            DecisionAction(
                action="buy",
                code=candidate.code,
                strategy_name=candidate.strategy_name,
                strategy_alias=candidate.strategy_alias,
                signal_family=candidate.signal_family,
                factor_hits=list(candidate.factor_hits or []),
                factor_snapshots=dict(candidate.factor_snapshots or {}),
                reason_lines=list(candidate.rationale),
                reason_key="candidate_buy",
                decision_layer="blue",
                reason_context={"signal_family": candidate.signal_family},
                lifecycle_state=extract_lifecycle_state(candidate.entry_context),
                reference_price=candidate.close_price,
                shares=shares,
                initial_stop_price=candidate.initial_stop_price,
                exit_plan=list(candidate.exit_plan),
                legacy_adapter=candidate.legacy_adapter,
            )
        )
    return actions


def _red_block_action(
    candidate: TradeCandidate,
    market_regime: MarketRegimeInput | None,
) -> DecisionAction | None:
    if market_regime is None or market_regime.allow_new_entries:
        return None
    return skip_action(
        candidate,
        [f"红色层 {market_regime.label} 区间：禁止新增仓位。"],
        reason_key="market_regime_blocked",
        decision_layer="red",
        reason_context={"label": market_regime.label},
    )


def _entry_budget(
    state: ModelPortfolioState,
    candidate: TradeCandidate,
    default_position_size: float,
    market_regime: MarketRegimeInput | None,
) -> float | None:
    requested_weight = float(candidate.profile.get("target_weight", default_position_size))
    budget = min(state.total_equity * requested_weight, state.cash)
    if market_regime is None or market_regime.max_exposure is None:
        return budget
    invested_equity = state.total_equity - state.cash
    exposure_cap = state.total_equity * market_regime.max_exposure
    capped_budget = min(budget, max(0.0, exposure_cap - invested_equity))
    return None if capped_budget <= 0 else capped_budget
