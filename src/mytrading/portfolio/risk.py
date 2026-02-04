"""
风险控制模块

提供组合级别的风险管理功能
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mytrading.portfolio.portfolio import Portfolio
    from mytrading.position.kelly import KellyPositionSizer


class RiskCheckStatus(Enum):
    """风险检查状态"""

    OK = "ok"
    REJECTED = "rejected"
    ADJUSTED = "adjusted"


@dataclass
class RiskCheckResult:
    """风险检查结果"""

    status: RiskCheckStatus
    message: str = ""
    adjusted_shares: int = 0

    @property
    def can_trade(self) -> bool:
        return self.status in (RiskCheckStatus.OK, RiskCheckStatus.ADJUSTED)


@dataclass
class RiskConfig:
    """风险控制配置"""

    max_positions: int = 5
    max_position_weight: float = 0.25
    max_total_position: float = 0.8
    min_position_weight: float = 0.05
    min_cash_reserve: float = 0.1
    min_trade_amount: float = 1000.0
    portfolio_stop_loss: float = 0.15


class RiskManager:
    """
    风险管理器

    负责检查交易是否符合风险控制规则，并计算合适的仓位大小
    """

    def __init__(
        self,
        config: RiskConfig | None = None,
        position_sizer: KellyPositionSizer | None = None,
    ) -> None:
        self.config = config or RiskConfig()
        self.position_sizer = position_sizer

    def check_can_open(
        self,
        portfolio: Portfolio,
        code: str,
        price: float,
        shares: int,
    ) -> RiskCheckResult:
        """
        检查是否可以开仓

        Parameters
        ----------
        portfolio : Portfolio
            投资组合
        code : str
            股票代码
        price : float
            买入价格
        shares : int
            买入股数

        Returns
        -------
        RiskCheckResult
            检查结果
        """
        # 已持有该股票
        if portfolio.has_position(code):
            return RiskCheckResult(
                status=RiskCheckStatus.REJECTED,
                message=f"已持有 {code}",
            )

        # 持仓数量限制
        if portfolio.position_count >= self.config.max_positions:
            return RiskCheckResult(
                status=RiskCheckStatus.REJECTED,
                message=f"持仓数量已达上限 {self.config.max_positions}",
            )

        trade_amount = price * shares
        equity = portfolio.total_equity

        # 最小交易金额
        if trade_amount < self.config.min_trade_amount:
            return RiskCheckResult(
                status=RiskCheckStatus.REJECTED,
                message=f"交易金额 {trade_amount:.0f} 低于最小限制 {self.config.min_trade_amount:.0f}",
            )

        # 现金保留检查
        min_cash = equity * self.config.min_cash_reserve
        available = portfolio.cash - min_cash
        if trade_amount > available:
            # 尝试调整股数
            adjusted_shares = int(available / price / 100) * 100
            if adjusted_shares <= 0:
                return RiskCheckResult(
                    status=RiskCheckStatus.REJECTED,
                    message=f"可用资金不足，需保留 {self.config.min_cash_reserve:.0%} 现金",
                )
            trade_amount = price * adjusted_shares

        # 单只最大仓位检查
        position_weight = trade_amount / equity
        if position_weight > self.config.max_position_weight:
            adjusted_shares = int(equity * self.config.max_position_weight / price / 100) * 100
            if adjusted_shares <= 0:
                return RiskCheckResult(
                    status=RiskCheckStatus.REJECTED,
                    message=f"仓位超过单只上限 {self.config.max_position_weight:.0%}",
                )
            trade_amount = price * adjusted_shares
            position_weight = trade_amount / equity

        # 总仓位检查
        new_total_position = portfolio.total_position_ratio + position_weight
        if new_total_position > self.config.max_total_position:
            # 计算可用的仓位空间
            available_weight = self.config.max_total_position - portfolio.total_position_ratio
            if available_weight < self.config.min_position_weight:
                return RiskCheckResult(
                    status=RiskCheckStatus.REJECTED,
                    message=f"总仓位将超过上限 {self.config.max_total_position:.0%}",
                )
            adjusted_shares = int(equity * available_weight / price / 100) * 100
            if adjusted_shares <= 0:
                return RiskCheckResult(
                    status=RiskCheckStatus.REJECTED,
                    message="可用仓位空间不足",
                )
            trade_amount = price * adjusted_shares

        # 最小仓位检查
        final_weight = trade_amount / equity
        if final_weight < self.config.min_position_weight:
            return RiskCheckResult(
                status=RiskCheckStatus.REJECTED,
                message=f"仓位 {final_weight:.1%} 低于最小限制 {self.config.min_position_weight:.0%}",
            )

        # 检查是否需要调整
        final_shares = int(trade_amount / price / 100) * 100
        if final_shares != shares:
            return RiskCheckResult(
                status=RiskCheckStatus.ADJUSTED,
                message=f"股数从 {shares} 调整为 {final_shares}",
                adjusted_shares=final_shares,
            )

        return RiskCheckResult(status=RiskCheckStatus.OK, adjusted_shares=shares)

    def calculate_position_size(
        self,
        portfolio: Portfolio,
        price: float,
        win_rate: float = 0.0,
        pl_ratio: float = 0.0,
    ) -> int:
        """
        计算建议的仓位大小

        Parameters
        ----------
        portfolio : Portfolio
            投资组合
        price : float
            买入价格
        win_rate : float
            历史胜率
        pl_ratio : float
            盈亏比

        Returns
        -------
        int
            建议买入股数（100的整数倍）
        """
        equity = portfolio.total_equity

        # 使用凯利公式计算仓位比例
        if self.position_sizer and win_rate > 0 and pl_ratio > 0:
            weight = self.position_sizer.calculate(win_rate, pl_ratio)
        else:
            # 默认等权重分配
            weight = 1.0 / self.config.max_positions

        # 应用仓位限制
        weight = min(weight, self.config.max_position_weight)
        weight = max(weight, self.config.min_position_weight)

        # 计算股数
        amount = equity * weight
        shares = int(amount / price / 100) * 100

        return shares

    def check_portfolio_stop_loss(
        self,
        portfolio: Portfolio,
    ) -> tuple[bool, str]:
        """
        检查组合是否触发止损

        Parameters
        ----------
        portfolio : Portfolio
            投资组合

        Returns
        -------
        tuple[bool, str]
            (是否触发止损, 原因)
        """
        drawdown = portfolio.current_drawdown
        if drawdown >= self.config.portfolio_stop_loss:
            return True, f"组合回撤 {drawdown:.1%} 超过止损线 {self.config.portfolio_stop_loss:.0%}"
        return False, ""
