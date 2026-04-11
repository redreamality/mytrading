# ABOUTME: 回测引擎交易操作模块，包含买入、卖出、滑点计算、仓位计算、卖出判断等函数。
"""回测引擎 — 交易操作（买入/卖出/滑点/仓位/卖出判断）"""
from __future__ import annotations

import logging
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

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
    config: BacktestConfig, capital: float, positions: list[Position],
    cost_calculator: CostCalculator, position_sizer: KellyPositionSizer,
    strategy_trades: dict[str, list[float]], portfolio: Portfolio,
    stop_loss_map: dict[str, StopLossCondition | None],
) -> tuple[bool, float]:
    """买入股票。Returns (是否成功, 更新后的 capital)"""
    from mytrading.backtest.models import Position as PositionCls

    if len(positions) >= config.max_positions:
        return False, capital
    if any(p.code == code for p in positions):
        return False, capital

    pos_size = get_position_size(
        strategy, config.use_kelly, config.position_size, position_sizer, strategy_trades,
    )
    buy_price = get_price_with_slippage(price, is_buy=True, slippage=config.slippage)
    shares = int(capital * pos_size / buy_price / 100) * 100
    if shares <= 0:
        return False, capital

    actual_cost = shares * buy_price
    commission = cost_calculator.calculate_buy_cost(actual_cost)
    total_cost = actual_cost + commission
    if total_cost > capital:
        return False, capital

    stop_loss = strategy.get_stop_loss() or config.default_stop_loss
    profit_runner = strategy.get_profit_runner()
    entry_context = strategy.get_entry_context(hist)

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

    if sell_ratio >= 1.0:
        sell_shares = position.shares
    elif position.shares >= 200:
        sell_shares = (position.shares // 200) * 100
    else:
        sell_shares = position.shares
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


def check_should_sell(
    strategy: StrategyBase, position: Position,
    current_bar: pd.Series, history: pd.DataFrame,
    current_date: date, config: BacktestConfig,
) -> tuple[bool, str, float]:
    """判断是否应该卖出，返回 (是否卖出, 退出原因, 卖出比例)"""
    from mytrading.stoploss import PositionInfo

    current_price = current_bar["close"]
    holding_days = (current_date - position.buy_date).days
    return_pct = (current_price - position.buy_price) / position.buy_price
    position_info = PositionInfo(
        code=position.code, buy_date=position.buy_date,
        buy_price=position.buy_price, shares=position.shares,
        entry_context=position.entry_context,
    )

    # 1. 策略级止损
    if position.stop_loss:
        should_exit, reason = position.stop_loss.should_exit(position_info, current_bar, history)
        if should_exit:
            return True, reason, 1.0
    # 2. 配置级止损
    if config.stop_loss and return_pct <= -config.stop_loss:
        return True, f"配置止损: {return_pct:.2%}", 1.0
    # 3. 策略主动卖出
    signal = strategy.get_sell_signal(position_info, current_bar, history)
    sell_ratio = 1.0
    if isinstance(signal, tuple) and len(signal) == 3:
        should_exit, reason, sell_ratio = signal
    else:
        should_exit, reason = signal
    if should_exit:
        sell_ratio = float(sell_ratio)
        if sell_ratio <= 0:
            return False, "", 0.0
        return True, reason, min(sell_ratio, 1.0)
    # 4. 放飞止盈
    if position.profit_runner:
        should_exit, reason = position.profit_runner.should_exit(position_info, current_bar, history)
        if should_exit:
            return True, reason, 1.0
    # 5. 固定比例止盈
    if config.take_profit and return_pct >= config.take_profit:
        return True, f"止盈: {return_pct:.2%}", 1.0
    # 6. 持仓天数到期
    if (not position.stop_loss and not position.profit_runner) and holding_days >= config.holding_days:
        return True, f"持仓到期: {holding_days}天", 1.0

    return False, "", 0.0
