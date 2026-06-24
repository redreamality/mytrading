# ABOUTME: 回测引擎交易操作模块，包含买入、卖出、滑点计算、仓位计算、卖出判断等函数。
"""回测引擎 — 交易操作（买入/卖出/滑点/仓位/卖出判断）"""
from __future__ import annotations

import logging
from datetime import date
from typing import TYPE_CHECKING, Any

import pandas as pd
from mytrading.backtest.research_mode import can_cover_buy, has_position_capacity
from mytrading.portfolio.lot_size import resolve_sell_shares

if TYPE_CHECKING:
    from mytrading.backtest.costs import CostCalculator
    from mytrading.backtest.models import BacktestConfig, Position, Trade
    from mytrading.portfolio import Portfolio
    from mytrading.position import KellyPositionSizer
    from mytrading.stoploss import StopLossCondition
    from mytrading.strategies import StrategyBase

logger = logging.getLogger(__name__)


def get_price_with_slippage(price: float, is_buy: bool, slippage: float) -> float:
    """计算含滑点的价格"""
    return price * (1 + slippage) if is_buy else price * (1 - slippage)


def get_position_size(
    strategy: StrategyBase, use_kelly: bool, default_size: float,
    position_sizer: KellyPositionSizer, strategy_trades: dict[str, list[float]],
) -> float:
    """获取仓位比例"""
    if not use_kelly:
        return default_size
    return position_sizer.calculate_from_returns(strategy_trades.get(strategy.name, []))


def execute_buy(
    code: str, price: float, current_date: date,
    strategy: StrategyBase, hist: pd.DataFrame, *,
    signal_date: date | None = None,
    current_bar: pd.Series | None = None,
    config: BacktestConfig, capital: float, positions: list[Position],
    cost_calculator: CostCalculator, position_sizer: KellyPositionSizer,
    strategy_trades: dict[str, list[float]], portfolio: Portfolio,
    stop_loss_map: dict[str, StopLossCondition | None],
) -> tuple[bool, float]:
    """买入股票。Returns (是否成功, 更新后的 capital)"""
    from mytrading.backtest.models import Position as PositionCls

    if not has_position_capacity(len(positions), 0, config):
        return False, capital
    if any(p.code == code for p in positions):
        return False, capital

    pos_size = get_position_size(
        strategy, config.use_kelly, config.position_size, position_sizer, strategy_trades,
    )
    buy_price = get_price_with_slippage(price, is_buy=True, slippage=config.slippage)
    # 用初始资金固定金额（非动态 capital）避免几何递减仓位 — 让每仓真实暴露稳定
    # use_fixed_position_size=False 还原老的 capital × pct 几何递减行为（用于 ablation）
    notional_base = config.initial_capital if config.use_fixed_position_size else capital
    target_notional = notional_base * pos_size
    shares = int(target_notional / buy_price / 100) * 100
    if shares <= 0:
        return False, capital

    actual_cost = shares * buy_price
    commission = cost_calculator.calculate_buy_cost(actual_cost)
    total_cost = actual_cost + commission
    if not can_cover_buy(total_cost, capital, config):
        return False, capital

    stop_loss = strategy.get_stop_loss() or config.default_stop_loss
    profit_runner = strategy.get_profit_runner()
    entry_context = strategy.get_entry_context(hist)
    if signal_date is not None:
        entry_context["signal_date"] = signal_date.isoformat()
    if current_bar is not None:
        entry_context["entry_buy_bar_low"] = float(current_bar["low"])
        entry_context["entry_buy_bar_open"] = float(current_bar["open"])
    stop_price = _initial_stop_price(strategy, hist, entry_context, stop_loss)
    if stop_price is not None:
        entry_context["initial_stop_price"] = stop_price
    entry_context["_factor_hits"] = list(strategy.get_factor_hits(hist))
    entry_context["_factor_snapshots"] = dict(strategy.get_factor_snapshots(hist))

    capital -= total_cost
    positions.append(PositionCls(
        code=code, buy_date=current_date, buy_price=buy_price, shares=shares,
        strategy_name=strategy.name, stop_loss=stop_loss,
        profit_runner=profit_runner, entry_context=entry_context,
    ))
    portfolio.open_position(
        code=code, buy_date=current_date, buy_price=buy_price,
        shares=shares, entry_context=entry_context,
        strategy_name=strategy.name, skip_risk_check=True,
    )
    stop_loss_map[code] = stop_loss
    logger.debug("BUY %s @ %.2f x %d on %s", code, buy_price, shares, current_date)
    return True, capital


def execute_sell(
    position: Position, price: float, current_date: date,
    exit_reason: str, sell_ratio: float, *,
    reason_key: str | None = None,
    decision_layer: str | None = None,
    reason_context: dict[str, Any] | None = None,
    decision_date: date | None = None,
    config: BacktestConfig, capital: float, trades: list[Trade],
    cost_calculator: CostCalculator, portfolio: Portfolio,
    stop_loss_map: dict[str, StopLossCondition | None],
    strategy_trades: dict[str, list[float]],
) -> tuple[Trade, bool, float]:
    """卖出股票。Returns (Trade, 是否全部平仓, 更新后的 capital)"""
    from mytrading.backtest.models import Trade as TradeClass

    sell_ratio = float(sell_ratio)
    if sell_ratio <= 0 or sell_ratio > 1:
        sell_ratio = 1.0

    sell_shares = resolve_sell_shares(position.shares, sell_ratio)
    sell_shares = max(1, min(sell_shares, position.shares))
    is_full_exit = sell_shares >= position.shares

    sell_price = get_price_with_slippage(price, is_buy=False, slippage=config.slippage)
    sell_amount = sell_shares * sell_price
    commission = cost_calculator.calculate_sell_cost(sell_amount)
    net_amount = sell_amount - commission
    capital += net_amount

    buy_cost = cost_calculator.calculate_buy_cost(sell_shares * position.buy_price)
    total_buy_cost = sell_shares * position.buy_price + buy_cost
    return_pct = (net_amount - total_buy_cost) / total_buy_cost
    holding_days = (current_date - position.buy_date).days

    trade = TradeClass(
        code=position.code, buy_date=position.buy_date,
        buy_price=position.buy_price, sell_date=current_date,
        sell_price=sell_price, shares=sell_shares,
        return_pct=return_pct, holding_days=holding_days,
        exit_reason=exit_reason, strategy_name=position.strategy_name,
        signal_family=position.entry_context.get("signal_family"),
        factor_hits=list(position.entry_context.get("_factor_hits", [])),
        reason_key=reason_key,
        decision_layer=decision_layer,
        reason_context=reason_context or {},
        lifecycle_state=_lifecycle_state(position.entry_context),
        buy_signal_date=position.entry_context.get("signal_date"),
        sell_decision_date=None if decision_date is None else decision_date.isoformat(),
        initial_stop_price=position.entry_context.get("initial_stop_price"),
    )
    trades.append(trade)
    portfolio.close_position(
        code=position.code, sell_date=current_date,
        sell_price=sell_price, exit_reason=exit_reason, shares=sell_shares,
    )
    if is_full_exit:
        stop_loss_map.pop(position.code, None)
    if position.strategy_name:
        strategy_trades.setdefault(position.strategy_name, []).append(return_pct)

    if is_full_exit:
        logger.debug("SELL %s @ %.2f x %d return=%.2f%% reason=%s on %s",
                      position.code, sell_price, sell_shares, return_pct * 100, exit_reason, current_date)
    else:
        position.shares -= sell_shares
        logger.debug("REDUCE %s @ %.2f x %d remain=%d reason=%s on %s",
                      position.code, sell_price, sell_shares, position.shares, exit_reason, current_date)
    return trade, is_full_exit, capital


def _initial_stop_price(strategy, hist: pd.DataFrame, context: dict, stop_loss) -> float | None:
    anchor_key = getattr(stop_loss, "anchor_key", None)
    tick_buffer = getattr(stop_loss, "tick_buffer", None)
    if anchor_key and tick_buffer is not None and anchor_key in context:
        return round(float(context[anchor_key]) - float(tick_buffer), 4)
    try:
        value = strategy.get_initial_stop_price(hist)
    except Exception:
        value = context.get("entry_low")
    return None if value is None else round(float(value), 4)


def _lifecycle_state(entry_context: dict) -> dict[str, Any]:
    keys = (
        "signal_family",
        "patience_days",
        "release_profit_done",
        "use_release_profit_lifecycle",
        "use_line_defense_lifecycle",
        "lady_first_trim_done",
        "lady_second_trim_done",
        "drip_done",
        "yellow_punch_through_threshold",
        "post_rise_exit_activate_profit",
        "use_zhixing_lifecycle",
    )
    return {key: entry_context[key] for key in keys if key in entry_context}
