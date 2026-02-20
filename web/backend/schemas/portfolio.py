# ABOUTME: Portfolio 持仓管理模块的 Pydantic 请求/响应模型，包含持仓、交易记录和分析聚合的数据结构。
"""Portfolio 持仓管理 Schema 定义。

Feature #116: 持仓 CRUD 数据模型
Feature #117: 交易记录数据模型
Feature #118: 持仓分析聚合数据模型
"""
from __future__ import annotations

from pydantic import BaseModel, Field


# --- 配置 ---

class PortfolioConfig(BaseModel):
    """组合配置。"""
    initial_cash: float = 1_000_000.0
    mode: str = "live"


class PortfolioConfigUpdate(BaseModel):
    """组合配置更新。"""
    initial_cash: float | None = None


# --- 持仓 (#116) ---

class HoldingCreate(BaseModel):
    """创建持仓请求。"""
    code: str = Field(..., description="股票代码")
    name: str = Field(default="", description="股票名称")
    buy_date: str = Field(..., description="买入日期 YYYY-MM-DD")
    buy_price: float = Field(..., gt=0, description="买入价格")
    shares: int = Field(..., gt=0, description="买入股数")
    strategy_name: str = Field(default="", description="策略名称")
    industry: str = Field(default="", description="行业")


class HoldingUpdate(BaseModel):
    """更新持仓请求。"""
    current_price: float | None = None
    name: str | None = None
    industry: str | None = None


class HoldingRecord(BaseModel):
    """持仓记录响应。"""
    code: str
    name: str = ""
    buy_date: str = ""
    buy_price: float = 0.0
    shares: int = 0
    current_price: float = 0.0
    strategy_name: str = ""
    industry: str = ""
    created_at: str = ""
    cost_basis: float = 0.0
    market_value: float = 0.0
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0
    position_ratio: float = 0.0


# --- 交易记录 (#117) ---

class BuyRequest(BaseModel):
    """买入请求。"""
    code: str
    name: str = ""
    buy_date: str
    buy_price: float = Field(..., gt=0)
    shares: int = Field(..., gt=0)
    strategy_name: str = ""
    industry: str = ""


class SellRequest(BaseModel):
    """卖出请求。"""
    code: str
    sell_date: str
    sell_price: float = Field(..., gt=0)
    shares: int = Field(..., gt=0)
    exit_reason: str = ""


class ClosedTradeRecord(BaseModel):
    """已平仓交易记录。"""
    code: str
    name: str = ""
    buy_date: str = ""
    sell_date: str = ""
    buy_price: float = 0.0
    sell_price: float = 0.0
    shares: int = 0
    return_pct: float = 0.0
    holding_days: int = 0
    exit_reason: str = ""
    strategy_name: str = ""
    gross_pnl: float = 0.0
    net_pnl: float = 0.0


# --- 持仓分析 (#118) ---

class PortfolioSummary(BaseModel):
    """组合汇总。"""
    total_assets: float = 0.0
    total_market_value: float = 0.0
    available_cash: float = 0.0
    total_pnl: float = 0.0
    total_pnl_pct: float = 0.0
    position_count: int = 0
    total_position_ratio: float = 0.0


class DistributionItem(BaseModel):
    """分布项。"""
    name: str
    value: float


class MonthlyReturn(BaseModel):
    """月度收益。"""
    month: str
    return_pct: float


class PortfolioAnalysis(BaseModel):
    """持仓分析聚合响应。"""
    summary: PortfolioSummary
    holdings: list[HoldingRecord] = []
    position_distribution: list[DistributionItem] = []
    industry_distribution: list[DistributionItem] = []
    equity_curve: list[list] = []
    drawdown_curve: list[list] = []
    monthly_returns: list[MonthlyReturn] = []
