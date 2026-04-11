"""Portfolio 核心类 — 统一管理投资组合状态"""
from __future__ import annotations

from copy import deepcopy
from datetime import date
from typing import TYPE_CHECKING, Iterator

from mytrading.portfolio.holding import ClosedTrade, Holding
from mytrading.portfolio.portfolio_ops import (
    CloseResult,
    OpenResult,
    TradeStatus,
    execute_close,
    execute_open,
)
from mytrading.portfolio.snapshot import PortfolioSnapshot

if TYPE_CHECKING:
    from mytrading.backtest.costs import CostCalculator
    from mytrading.portfolio.risk import RiskManager


class Portfolio:
    """投资组合 — 管理现金、持仓、交易记录，提供状态查询和风险控制"""

    def __init__(
        self,
        initial_cash: float,
        cost_calculator: CostCalculator | None = None,
        risk_manager: RiskManager | None = None,
    ) -> None:
        self._initial_cash = initial_cash
        self._cash = initial_cash
        self._holdings: dict[str, Holding] = {}
        self._trades: list[ClosedTrade] = []
        self._snapshots: list[PortfolioSnapshot] = []
        self._peak_equity = initial_cash
        self.cost_calculator = cost_calculator
        self.risk_manager = risk_manager

    # ========== 属性 ==========

    @property
    def cash(self) -> float:
        return self._cash

    @property
    def holdings(self) -> dict[str, Holding]:
        return dict(self._holdings)

    @property
    def trades(self) -> list[ClosedTrade]:
        return list(self._trades)

    @property
    def position_count(self) -> int:
        return len(self._holdings)

    @property
    def total_market_value(self) -> float:
        return sum(h.market_value for h in self._holdings.values())

    @property
    def total_equity(self) -> float:
        return self._cash + self.total_market_value

    @property
    def total_position_ratio(self) -> float:
        equity = self.total_equity
        return 0.0 if equity <= 0 else self.total_market_value / equity

    @property
    def available_cash(self) -> float:
        if self.risk_manager:
            min_cash = self.total_equity * self.risk_manager.config.min_cash_reserve
            return max(0, self._cash - min_cash)
        return self._cash

    @property
    def peak_equity(self) -> float:
        return self._peak_equity

    @property
    def current_drawdown(self) -> float:
        if self._peak_equity <= 0:
            return 0.0
        return (self._peak_equity - self.total_equity) / self._peak_equity

    # ========== 持仓查询 ==========

    def has_position(self, code: str) -> bool:
        return code in self._holdings

    def get_holding(self, code: str) -> Holding | None:
        return self._holdings.get(code)

    def get_position_weight(self, code: str) -> float:
        if code not in self._holdings:
            return 0.0
        equity = self.total_equity
        return 0.0 if equity <= 0 else self._holdings[code].market_value / equity

    def iter_holdings(self) -> Iterator[Holding]:
        return iter(self._holdings.values())

    # ========== 交易操作 ==========

    def open_position(
        self, code: str, buy_date: date, buy_price: float, shares: int,
        entry_context: dict | None = None, strategy_name: str = "",
        skip_risk_check: bool = False,
    ) -> OpenResult:
        result, new_cash = execute_open(
            code=code, buy_date=buy_date, buy_price=buy_price, shares=shares,
            cash=self._cash, entry_context=entry_context,
            strategy_name=strategy_name, skip_risk_check=skip_risk_check,
            risk_manager=self.risk_manager,
            cost_calculator=self.cost_calculator, portfolio=self,
        )
        if result.success and result.holding:
            self._cash = new_cash
            self._holdings[code] = result.holding
        return result

    def close_position(
        self, code: str, sell_date: date, sell_price: float,
        exit_reason: str = "", shares: int | None = None,
    ) -> CloseResult:
        if code not in self._holdings:
            return CloseResult(status=TradeStatus.FAILED, message=f"未持有 {code}")
        holding = self._holdings[code]
        result, cash_received = execute_close(
            holding=holding, sell_date=sell_date, sell_price=sell_price,
            exit_reason=exit_reason, shares=shares,
            cost_calculator=self.cost_calculator,
        )
        if result.success and result.trade:
            self._cash += cash_received
            if result.trade.shares >= holding.shares:
                del self._holdings[code]
            else:
                holding.shares -= result.trade.shares
            self._trades.append(result.trade)
        return result

    def close_all(
        self, sell_date: date, prices: dict[str, float], exit_reason: str = "",
    ) -> list[CloseResult]:
        results = []
        for code in list(self._holdings):
            if code in prices:
                results.append(self.close_position(code, sell_date, prices[code], exit_reason))
        return results

    # ========== 状态更新 ==========

    def update_prices(self, prices: dict[str, float]) -> None:
        for code, holding in self._holdings.items():
            if code in prices:
                holding.update_price(prices[code])
        current_equity = self.total_equity
        if current_equity > self._peak_equity:
            self._peak_equity = current_equity

    def take_snapshot(self, snapshot_date: date) -> PortfolioSnapshot:
        snapshot = PortfolioSnapshot(
            date=snapshot_date, cash=self._cash, holdings=deepcopy(self._holdings),
        )
        self._snapshots.append(snapshot)
        return snapshot

    # ========== 指标 ==========

    def get_equity_curve(self) -> list[float]:
        return [s.total_equity for s in self._snapshots]

    def get_trade_returns(self) -> list[float]:
        return [t.return_pct for t in self._trades]

    def get_snapshots(self) -> list[PortfolioSnapshot]:
        return list(self._snapshots)
