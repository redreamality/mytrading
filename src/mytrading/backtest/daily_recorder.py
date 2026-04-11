# ABOUTME: 每日状态记录与清仓模块。负责计算组合价值、构建每日持仓/交易记录、
# 回测结束时清仓，供回测引擎 run() 调用。
"""
回测引擎 — 每日记录 / 清仓

提供组合价值计算、每日记录构建、回测结束清仓等函数。
"""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

from mytrading.backtest.signal_cache import filter_by_date

if TYPE_CHECKING:
    from mytrading.backtest.costs import CostCalculator
    from mytrading.backtest.models import DailyRecord, Position, Trade
    from mytrading.portfolio import Portfolio
    from mytrading.stoploss import StopLossCondition
    from mytrading.strategies import StrategyBase


def get_portfolio_value(
    capital: float,
    positions: list[Position],
    data: dict[str, pd.DataFrame],
    current_date: date,
) -> float:
    """计算当前组合价值"""
    value = capital
    for pos in positions:
        if pos.code in data:
            df = data[pos.code]
            row = filter_by_date(df, current_date, "eq")
            if not row.empty:
                value += pos.shares * float(row.iloc[0]["close"])
            else:
                value += pos.shares * pos.buy_price
    return value


def build_daily_record(
    current_date: date,
    capital: float,
    positions: list[Position],
    prices: dict[str, float],
    portfolio_value: float,
    trades: list[Trade],
    trades_before_today: int,
) -> tuple[DailyRecord, int]:
    """
    构建当日 DailyRecord。

    Returns (DailyRecord, 新的 trades_before_today 值)
    """
    from mytrading.backtest.models import DailyRecord as DRClass

    holdings_info = []
    for pos in positions:
        current_price = prices.get(pos.code, pos.buy_price)
        market_value = pos.shares * current_price
        unrealized_pnl = market_value - pos.shares * pos.buy_price
        unrealized_pnl_pct = (
            (current_price - pos.buy_price) / pos.buy_price
            if pos.buy_price > 0 else 0
        )
        weight = market_value / portfolio_value if portfolio_value > 0 else 0
        holdings_info.append({
            "code": pos.code,
            "shares": pos.shares,
            "buy_date": str(pos.buy_date),
            "buy_price": pos.buy_price,
            "current_price": current_price,
            "market_value": market_value,
            "unrealized_pnl": unrealized_pnl,
            "unrealized_pnl_pct": unrealized_pnl_pct,
            "weight": weight,
        })

    trades_today = [t.to_dict() for t in trades[trades_before_today:]]
    new_trades_before = len(trades)

    position_ratio = (
        (portfolio_value - capital) / portfolio_value if portfolio_value > 0 else 0
    )
    record = DRClass(
        date=str(current_date),
        cash=capital,
        equity=portfolio_value,
        position_ratio=position_ratio,
        holdings=holdings_info,
        trades_today=trades_today,
    )
    return record, new_trades_before


def liquidate_positions(
    positions: list[Position],
    data: dict[str, pd.DataFrame],
    final_date: date,
    *,
    config,
    capital: float,
    trades: list[Trade],
    cost_calculator: CostCalculator,
    portfolio: Portfolio,
    stop_loss_map: dict[str, StopLossCondition | None],
    strategy_trades: dict[str, list[float]],
) -> float:
    """
    回测结束时清仓所有持仓。

    Returns 更新后的 capital。
    """
    from mytrading.backtest.engine_trading import execute_sell

    for pos in positions[:]:
        if pos.code in data:
            df = data[pos.code]
            row = filter_by_date(df, final_date, "eq")
            if not row.empty:
                price = float(row.iloc[0]["close"])
                _, is_full_exit, capital = execute_sell(
                    pos, price, final_date, "回测结束清仓", 1.0,
                    config=config, capital=capital, trades=trades,
                    cost_calculator=cost_calculator, portfolio=portfolio,
                    stop_loss_map=stop_loss_map,
                    strategy_trades=strategy_trades,
                )
                if is_full_exit and pos in positions:
                    positions.remove(pos)
        elif pos in positions:
            positions.remove(pos)
    return capital
