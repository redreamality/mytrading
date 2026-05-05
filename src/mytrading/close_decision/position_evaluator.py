from __future__ import annotations

import pandas as pd

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.decision_actions import hold_action, sell_action, trim_action
from mytrading.close_decision.decision_bundle import DecisionAction
from mytrading.close_decision.model_portfolio import ModelPortfolioState, ModelPosition
from mytrading.close_decision.position_rules import history_until, normalize_sell_signal, refresh_position_profile
from mytrading.close_decision.zhixing_lifecycle import evaluate_zhixing_lifecycle
from mytrading.portfolio.lot_size import resolve_sell_shares
from mytrading.strategies import get_strategy


def evaluate_existing_positions(
    *,
    state: ModelPortfolioState,
    held_candidates: dict[tuple[str, str], TradeCandidate],
    data: dict[str, pd.DataFrame],
    decision_date,
    warnings: list[str],
) -> list[DecisionAction]:
    kept_positions: list[ModelPosition] = []
    actions: list[DecisionAction] = []
    for position in sorted(state.positions, key=lambda item: item.code):
        hist = history_until(data.get(position.code), decision_date)
        if hist is None or hist.empty:
            warnings.append(f"{position.code} 缺少 {decision_date} 收盘数据，沿用上一状态。")
            kept_positions.append(position)
            actions.append(hold_action(position, ["缺少最新收盘数据，保持上一状态。"]))
            continue
        position.current_price = float(hist["close"].iloc[-1])
        candidate = held_candidates.get((position.code, position.strategy_name))
        decision = resolve_existing_position(position, hist, candidate)
        _apply_position_decision(state, position, candidate, decision, kept_positions)
        actions.append(decision)
    state.positions = kept_positions
    return actions


def resolve_existing_position(
    position: ModelPosition,
    hist: pd.DataFrame,
    candidate: TradeCandidate | None,
) -> DecisionAction:
    current_bar = hist.iloc[-1]
    close_price = float(current_bar["close"])
    if position.initial_stop_price is not None and close_price <= position.initial_stop_price:
        return sell_action(
            position,
            [f"收盘价 {close_price:.2f} 跌破初始止损 {position.initial_stop_price:.2f}。"],
            reason_key="initial_stop_breach",
            decision_layer="risk",
        )
    lifecycle = evaluate_zhixing_lifecycle(position, hist)
    if lifecycle is not None:
        position.entry_context = lifecycle.updated_context
        if lifecycle.action == "sell":
            return sell_action(position, lifecycle.reason_lines, reason_key=lifecycle.reason_key, decision_layer=lifecycle.decision_layer, reason_context=lifecycle.reason_context)
        if lifecycle.action == "trim":
            sold_shares = resolve_sell_shares(position.shares, lifecycle.sell_ratio)
            if sold_shares > 0:
                return trim_action(position, lifecycle.reason_lines, sell_ratio=lifecycle.sell_ratio, shares=sold_shares, reason_key=lifecycle.reason_key, decision_layer=lifecycle.decision_layer, reason_context=lifecycle.reason_context)
        if lifecycle.action == "hold":
            return hold_action(position, lifecycle.reason_lines, reason_key=lifecycle.reason_key, decision_layer=lifecycle.decision_layer, reason_context=lifecycle.reason_context)
    strategy = get_strategy(position.strategy_name, **position.strategy_params)
    stop_loss = strategy.get_stop_loss()
    if stop_loss:
        triggered, reason = stop_loss.should_exit(position.to_position_info(), current_bar, hist)
        if triggered:
            return sell_action(position, [reason], reason_key="strategy_stop_loss", decision_layer="risk")
    should_exit, reason, sell_ratio = normalize_sell_signal(strategy.get_sell_signal(position.to_position_info(), current_bar, hist))
    if should_exit:
        sold_shares = resolve_sell_shares(position.shares, sell_ratio)
        if 0 < sold_shares < position.shares:
            return trim_action(position, [reason], sell_ratio=sell_ratio, shares=sold_shares, reason_key="strategy_trim_signal", decision_layer="strategy")
        return sell_action(position, [reason], reason_key="strategy_sell_signal", decision_layer="strategy")
    message = "信号延续且未触发卖出条件，继续持有。" if candidate else "未触发卖出条件，继续持有。"
    return hold_action(position, [message], reason_key="position_hold", decision_layer="strategy")


def _apply_position_decision(
    state: ModelPortfolioState,
    position: ModelPosition,
    candidate: TradeCandidate | None,
    decision: DecisionAction,
    kept_positions: list[ModelPosition],
) -> None:
    if decision.action == "sell":
        state.cash += position.market_value
        return
    if decision.action == "trim":
        sold_shares = int(decision.shares or 0)
        state.cash += sold_shares * position.current_price
        position.shares -= sold_shares
    refresh_position_profile(position, candidate)
    kept_positions.append(position)
