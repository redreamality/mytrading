from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.decision_actions import (
    action_order,
    fill_target_weights,
    hold_action,
    sell_action,
    skip_action,
)
from mytrading.close_decision.decision_bundle import DecisionAction, DecisionBundle
from mytrading.close_decision.model_portfolio import ModelPortfolioState, ModelPosition
from mytrading.strategies import get_strategy


def build_close_decision(
    *,
    decision_date: date,
    candidates: list[TradeCandidate],
    state_before: ModelPortfolioState,
    data: dict[str, pd.DataFrame],
    max_positions: int,
    default_position_size: float,
) -> tuple[DecisionBundle, ModelPortfolioState]:
    warnings: list[str] = []
    working_state = ModelPortfolioState.from_dict(state_before.to_dict())
    held_candidates: dict[tuple[str, str], TradeCandidate] = {}
    for candidate in candidates:
        held_candidates[(candidate.code, candidate.strategy_name)] = candidate
    actions = _evaluate_existing_positions(
        decision_date=decision_date,
        state=working_state,
        held_candidates=held_candidates,
        data=data,
        warnings=warnings,
    )
    actions.extend(
        _allocate_new_positions(
            decision_date=decision_date,
            state=working_state,
            candidates=candidates,
            max_positions=max_positions,
            default_position_size=default_position_size,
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
        },
        candidates=candidates,
        actions=sorted(actions, key=action_order),
        resulting_state=working_state.to_dict(),
        warnings=warnings,
    )
    return bundle, working_state


def _evaluate_existing_positions(
    *,
    decision_date: date,
    state: ModelPortfolioState,
    held_candidates: dict[tuple[str, str], TradeCandidate],
    data: dict[str, pd.DataFrame],
    warnings: list[str],
) -> list[DecisionAction]:
    kept_positions: list[ModelPosition] = []
    actions: list[DecisionAction] = []
    for position in sorted(state.positions, key=lambda item: item.code):
        hist = _history_until(data.get(position.code), decision_date)
        if hist is None or hist.empty:
            warnings.append(f"{position.code} 缺少 {decision_date} 收盘数据，沿用上一状态。")
            kept_positions.append(position)
            actions.append(hold_action(position, ["缺少最新收盘数据，保持上一状态。"]))
            continue
        position.current_price = float(hist["close"].iloc[-1])
        matched_candidate = held_candidates.get((position.code, position.strategy_name))
        decision = _resolve_existing_position(position, hist, matched_candidate)
        if decision.action == "sell":
            state.cash += position.market_value
        else:
            candidate = held_candidates.get((position.code, position.strategy_name))
            if candidate and candidate.initial_stop_price is not None:
                current_stop = position.initial_stop_price or candidate.initial_stop_price
                position.initial_stop_price = max(current_stop, candidate.initial_stop_price)
                position.exit_plan = list(candidate.exit_plan)
                position.profile = dict(candidate.profile)
                position.rationale = list(candidate.rationale)
            kept_positions.append(position)
        actions.append(decision)
    state.positions = kept_positions
    return actions


def _resolve_existing_position(
    position: ModelPosition,
    hist: pd.DataFrame,
    candidate: TradeCandidate | None,
) -> DecisionAction:
    current_bar = hist.iloc[-1]
    if position.initial_stop_price is not None and float(current_bar["close"]) <= position.initial_stop_price:
        return sell_action(position, [f"收盘价 {float(current_bar['close']):.2f} 跌破初始止损 {position.initial_stop_price:.2f}。"])
    strategy = get_strategy(position.strategy_name, **position.strategy_params)
    stop_loss = strategy.get_stop_loss()
    if stop_loss:
        triggered, reason = stop_loss.should_exit(position.to_position_info(), current_bar, hist)
        if triggered:
            return sell_action(position, [reason])
    sell_signal = strategy.get_sell_signal(position.to_position_info(), current_bar, hist)
    if sell_signal[0]:
        return sell_action(position, [sell_signal[1]])
    reason = "未触发卖出条件，继续持有。"
    if candidate:
        reason = "信号延续且未触发卖出条件，继续持有。"
    return hold_action(position, [reason])


def _allocate_new_positions(
    *,
    decision_date: date,
    state: ModelPortfolioState,
    candidates: list[TradeCandidate],
    max_positions: int,
    default_position_size: float,
) -> list[DecisionAction]:
    actions: list[DecisionAction] = []
    occupied_codes = {position.code for position in state.positions}
    for candidate in candidates:
        if candidate.code in occupied_codes:
            continue
        if len(state.positions) >= max_positions:
            actions.append(skip_action(candidate, ["达到最大持仓数，跳过新开仓。"]))
            continue
        requested_weight = float(candidate.profile.get("target_weight", default_position_size))
        budget = min(state.total_equity * requested_weight, state.cash)
        shares = int(budget / candidate.close_price / 100) * 100
        if shares <= 0:
            actions.append(skip_action(candidate, ["可用现金不足以按整手建仓。"]))
            continue
        position = ModelPosition.from_candidate(candidate, shares=shares, entry_date=decision_date)
        state.cash -= shares * candidate.close_price
        state.positions.append(position)
        occupied_codes.add(candidate.code)
        actions.append(
            DecisionAction(
                action="buy",
                code=candidate.code,
                strategy_name=candidate.strategy_name,
                strategy_alias=candidate.strategy_alias,
                reason_lines=list(candidate.rationale),
                reference_price=candidate.close_price,
                shares=shares,
                initial_stop_price=candidate.initial_stop_price,
                exit_plan=list(candidate.exit_plan),
                legacy_adapter=candidate.legacy_adapter,
            )
        )
    return actions


def _fill_target_weights(
    actions: list[DecisionAction],
    state: ModelPortfolioState,
) -> list[DecisionAction]:
    equity = state.total_equity
    weights = {position.code: (position.market_value / equity if equity > 0 else 0.0) for position in state.positions}
    for action in actions:
        action.target_weight = 0.0 if action.action == "sell" else weights.get(action.code, 0.0)
    return actions


def _history_until(df: pd.DataFrame | None, decision_date: date) -> pd.DataFrame | None:
    if df is None:
        return None
    return df[df["date"] <= decision_date]
