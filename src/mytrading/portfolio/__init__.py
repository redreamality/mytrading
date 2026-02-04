"""
投资组合管理模块

提供统一的投资组合状态管理，包括：
- 持仓管理 (Holding, ClosedTrade)
- 组合快照 (PortfolioSnapshot)
- 风险控制 (RiskConfig, RiskManager)
- Portfolio 核心类
"""
from __future__ import annotations

from mytrading.portfolio.holding import ClosedTrade, Holding
from mytrading.portfolio.portfolio import (
    CloseResult,
    OpenResult,
    Portfolio,
    TradeStatus,
)
from mytrading.portfolio.risk import (
    RiskCheckResult,
    RiskCheckStatus,
    RiskConfig,
    RiskManager,
)
from mytrading.portfolio.snapshot import PortfolioSnapshot

__all__ = [
    # holding
    "Holding",
    "ClosedTrade",
    # snapshot
    "PortfolioSnapshot",
    # risk
    "RiskConfig",
    "RiskCheckResult",
    "RiskCheckStatus",
    "RiskManager",
    # portfolio
    "Portfolio",
    "OpenResult",
    "CloseResult",
    "TradeStatus",
]
