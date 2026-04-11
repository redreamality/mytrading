"""
开仓 / 平仓操作的具体执行逻辑

Portfolio 类调用此模块完成交易，自身仅负责编排。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import TYPE_CHECKING

from mytrading.portfolio.holding import ClosedTrade, Holding

if TYPE_CHECKING:
    from mytrading.backtest.costs import CostCalculator
    from mytrading.portfolio.risk import RiskManager


class TradeStatus(Enum):
    """交易状态"""

    SUCCESS = "success"
    FAILED = "failed"
    ADJUSTED = "adjusted"


@dataclass
class OpenResult:
    """开仓结果"""

    status: TradeStatus
    message: str = ""
    holding: Holding | None = None
    cost: float = 0.0

    @property
    def success(self) -> bool:
        return self.status in (TradeStatus.SUCCESS, TradeStatus.ADJUSTED)


@dataclass
class CloseResult:
    """平仓结果"""

    status: TradeStatus
    message: str = ""
    trade: ClosedTrade | None = None
    cost: float = 0.0

    @property
    def success(self) -> bool:
        return self.status == TradeStatus.SUCCESS


def execute_open(
    *,
    code: str,
    buy_date: date,
    buy_price: float,
    shares: int,
    cash: float,
    entry_context: dict | None,
    strategy_name: str,
    skip_risk_check: bool,
    risk_manager: RiskManager | None,
    cost_calculator: CostCalculator | None,
    portfolio: object,
) -> tuple[OpenResult, float]:
    """执行开仓，返回 (结果, 新现金余额)。"""
    # 风险检查
    if not skip_risk_check and risk_manager:
        check_result = risk_manager.check_can_open(
            portfolio, code, buy_price, shares
        )
        if not check_result.can_trade:
            return OpenResult(status=TradeStatus.FAILED, message=check_result.message), cash
        if check_result.adjusted_shares != shares:
            shares = check_result.adjusted_shares

    # 计算交易费用
    trade_amount = buy_price * shares
    buy_cost = 0.0
    if cost_calculator:
        buy_cost = cost_calculator.calculate_buy_cost(trade_amount)

    total_cost = trade_amount + buy_cost

    # 检查现金是否足够
    if total_cost > cash:
        return OpenResult(
            status=TradeStatus.FAILED,
            message=f"现金不足: 需要 {total_cost:.2f}, 可用 {cash:.2f}",
        ), cash

    # 创建持仓
    holding = Holding(
        code=code,
        buy_date=buy_date,
        buy_price=buy_price,
        shares=shares,
        entry_context=entry_context or {},
        strategy_name=strategy_name,
        current_price=buy_price,
        highest_price=buy_price,
    )

    new_cash = cash - total_cost
    return OpenResult(status=TradeStatus.SUCCESS, holding=holding, cost=buy_cost), new_cash


def execute_close(
    *,
    holding: Holding,
    sell_date: date,
    sell_price: float,
    exit_reason: str,
    shares: int | None,
    cost_calculator: CostCalculator | None,
) -> tuple[CloseResult, float]:
    """执行平仓，返回 (结果, 回收现金)。"""
    sell_shares = holding.shares if shares is None else int(shares)
    if sell_shares <= 0 or sell_shares > holding.shares:
        return CloseResult(
            status=TradeStatus.FAILED,
            message=f"无效卖出股数: {sell_shares}, 持仓: {holding.shares}",
        ), 0.0

    trade_amount = sell_price * sell_shares

    # 计算交易费用
    sell_cost = 0.0
    buy_cost = 0.0
    if cost_calculator:
        sell_cost = cost_calculator.calculate_sell_cost(trade_amount)
        buy_cost = cost_calculator.calculate_buy_cost(holding.buy_price * sell_shares)

    # 计算收益
    gross_return = (sell_price - holding.buy_price) / holding.buy_price
    holding_days = (sell_date - holding.buy_date).days

    trade = ClosedTrade(
        code=holding.code,
        buy_date=holding.buy_date,
        sell_date=sell_date,
        buy_price=holding.buy_price,
        sell_price=sell_price,
        shares=sell_shares,
        return_pct=gross_return,
        holding_days=holding_days,
        exit_reason=exit_reason,
        strategy_name=holding.strategy_name,
        buy_cost=buy_cost,
        sell_cost=sell_cost,
    )

    cash_received = trade_amount - sell_cost
    return CloseResult(status=TradeStatus.SUCCESS, trade=trade, cost=sell_cost), cash_received
