"""
Portfolio 核心类

统一管理投资组合状态，提供开仓、平仓、状态查询等功能
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import TYPE_CHECKING, Iterator

from mytrading.portfolio.holding import ClosedTrade, Holding
from mytrading.portfolio.snapshot import PortfolioSnapshot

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


class Portfolio:
    """
    投资组合

    统一管理现金、持仓、交易记录，提供组合级别的状态查询和风险控制
    """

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
        """当前现金"""
        return self._cash

    @property
    def holdings(self) -> dict[str, Holding]:
        """当前持仓（只读副本）"""
        return dict(self._holdings)

    @property
    def trades(self) -> list[ClosedTrade]:
        """历史交易记录（只读副本）"""
        return list(self._trades)

    @property
    def position_count(self) -> int:
        """持仓数量"""
        return len(self._holdings)

    @property
    def total_market_value(self) -> float:
        """持仓总市值"""
        return sum(h.market_value for h in self._holdings.values())

    @property
    def total_equity(self) -> float:
        """总权益"""
        return self._cash + self.total_market_value

    @property
    def total_position_ratio(self) -> float:
        """总仓位比例"""
        equity = self.total_equity
        if equity <= 0:
            return 0.0
        return self.total_market_value / equity

    @property
    def available_cash(self) -> float:
        """可用资金（考虑最小现金保留）"""
        if self.risk_manager:
            min_cash = self.total_equity * self.risk_manager.config.min_cash_reserve
            return max(0, self._cash - min_cash)
        return self._cash

    @property
    def peak_equity(self) -> float:
        """历史最高权益"""
        return self._peak_equity

    @property
    def current_drawdown(self) -> float:
        """当前回撤"""
        if self._peak_equity <= 0:
            return 0.0
        return (self._peak_equity - self.total_equity) / self._peak_equity

    # ========== 持仓查询 ==========

    def has_position(self, code: str) -> bool:
        """是否持有某股票"""
        return code in self._holdings

    def get_holding(self, code: str) -> Holding | None:
        """获取持仓信息"""
        return self._holdings.get(code)

    def get_position_weight(self, code: str) -> float:
        """获取单只股票的仓位权重"""
        if code not in self._holdings:
            return 0.0
        equity = self.total_equity
        if equity <= 0:
            return 0.0
        return self._holdings[code].market_value / equity

    def iter_holdings(self) -> Iterator[Holding]:
        """迭代所有持仓"""
        return iter(self._holdings.values())

    # ========== 交易操作 ==========

    def open_position(
        self,
        code: str,
        buy_date: date,
        buy_price: float,
        shares: int,
        entry_context: dict | None = None,
        strategy_name: str = "",
        skip_risk_check: bool = False,
    ) -> OpenResult:
        """
        开仓

        Parameters
        ----------
        code : str
            股票代码
        buy_date : date
            买入日期
        buy_price : float
            买入价格
        shares : int
            买入股数
        entry_context : dict, optional
            入场上下文
        strategy_name : str, optional
            策略名称
        skip_risk_check : bool, optional
            是否跳过风险检查

        Returns
        -------
        OpenResult
            开仓结果
        """
        # 风险检查
        if not skip_risk_check and self.risk_manager:
            check_result = self.risk_manager.check_can_open(
                self, code, buy_price, shares
            )
            if not check_result.can_trade:
                return OpenResult(
                    status=TradeStatus.FAILED,
                    message=check_result.message,
                )
            if check_result.adjusted_shares != shares:
                shares = check_result.adjusted_shares

        # 计算交易费用
        trade_amount = buy_price * shares
        buy_cost = 0.0
        if self.cost_calculator:
            buy_cost = self.cost_calculator.calculate_buy_cost(trade_amount)

        total_cost = trade_amount + buy_cost

        # 检查现金是否足够
        if total_cost > self._cash:
            return OpenResult(
                status=TradeStatus.FAILED,
                message=f"现金不足: 需要 {total_cost:.2f}, 可用 {self._cash:.2f}",
            )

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

        # 更新状态
        self._cash -= total_cost
        self._holdings[code] = holding

        return OpenResult(
            status=TradeStatus.SUCCESS,
            holding=holding,
            cost=buy_cost,
        )

    def close_position(
        self,
        code: str,
        sell_date: date,
        sell_price: float,
        exit_reason: str = "",
        shares: int | None = None,
    ) -> CloseResult:
        """
        平仓

        Parameters
        ----------
        code : str
            股票代码
        sell_date : date
            卖出日期
        sell_price : float
            卖出价格
        exit_reason : str, optional
            退出原因
        shares : int | None, optional
            卖出股数。None 表示全平；指定时执行部分平仓。

        Returns
        -------
        CloseResult
            平仓结果
        """
        if code not in self._holdings:
            return CloseResult(
                status=TradeStatus.FAILED,
                message=f"未持有 {code}",
            )

        holding = self._holdings[code]
        sell_shares = holding.shares if shares is None else int(shares)
        if sell_shares <= 0 or sell_shares > holding.shares:
            return CloseResult(
                status=TradeStatus.FAILED,
                message=f"无效卖出股数: {sell_shares}, 持仓: {holding.shares}",
            )

        trade_amount = sell_price * sell_shares

        # 计算交易费用
        sell_cost = 0.0
        buy_cost = 0.0
        if self.cost_calculator:
            sell_cost = self.cost_calculator.calculate_sell_cost(trade_amount)
            buy_cost = self.cost_calculator.calculate_buy_cost(
                holding.buy_price * sell_shares
            )

        # 计算收益
        gross_return = (sell_price - holding.buy_price) / holding.buy_price
        holding_days = (sell_date - holding.buy_date).days

        # 创建交易记录
        trade = ClosedTrade(
            code=code,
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

        # 更新状态
        self._cash += trade_amount - sell_cost
        if sell_shares >= holding.shares:
            del self._holdings[code]
        else:
            holding.shares -= sell_shares
        self._trades.append(trade)

        return CloseResult(
            status=TradeStatus.SUCCESS,
            trade=trade,
            cost=sell_cost,
        )

    def close_all(
        self,
        sell_date: date,
        prices: dict[str, float],
        exit_reason: str = "",
    ) -> list[CloseResult]:
        """
        平仓所有持仓

        Parameters
        ----------
        sell_date : date
            卖出日期
        prices : dict[str, float]
            各股票的卖出价格
        exit_reason : str, optional
            退出原因

        Returns
        -------
        list[CloseResult]
            平仓结果列表
        """
        results = []
        codes = list(self._holdings.keys())
        for code in codes:
            if code in prices:
                result = self.close_position(code, sell_date, prices[code], exit_reason)
                results.append(result)
        return results

    # ========== 状态更新 ==========

    def update_prices(self, prices: dict[str, float]) -> None:
        """
        更新持仓价格

        Parameters
        ----------
        prices : dict[str, float]
            各股票的最新价格
        """
        for code, holding in self._holdings.items():
            if code in prices:
                holding.update_price(prices[code])

        # 更新峰值
        current_equity = self.total_equity
        if current_equity > self._peak_equity:
            self._peak_equity = current_equity

    def take_snapshot(self, snapshot_date: date) -> PortfolioSnapshot:
        """
        创建组合快照

        Parameters
        ----------
        snapshot_date : date
            快照日期

        Returns
        -------
        PortfolioSnapshot
            组合快照
        """
        snapshot = PortfolioSnapshot(
            date=snapshot_date,
            cash=self._cash,
            holdings=deepcopy(self._holdings),
        )
        self._snapshots.append(snapshot)
        return snapshot

    # ========== 指标 ==========

    def get_equity_curve(self) -> list[float]:
        """获取权益曲线"""
        return [s.total_equity for s in self._snapshots]

    def get_trade_returns(self) -> list[float]:
        """获取交易收益率序列"""
        return [t.return_pct for t in self._trades]

    def get_snapshots(self) -> list[PortfolioSnapshot]:
        """获取所有快照"""
        return list(self._snapshots)
