"""Dashboard API 响应模型。"""
from __future__ import annotations

from pydantic import BaseModel


class DataTypeStatus(BaseModel):
    """单个数据类型的同步状态。"""
    synced: bool = False
    count: int = 0
    latest_date: str | None = None


class StrategyInfo(BaseModel):
    """策略信息。"""
    name: str
    description: str
    enabled: bool


class LatestSelectionSummary(BaseModel):
    """最近一次选股结果摘要。"""
    date: str
    strategy: str
    stock_count: int


class LatestBacktestSummary(BaseModel):
    """最近一次回测结果摘要。"""
    strategy_name: str
    total_return: float
    date_range: str


class DashboardOverviewResponse(BaseModel):
    """GET /api/dashboard/overview 响应。"""
    data_status: dict[str, DataTypeStatus]
    latest_trading_date: str | None = None
    strategies: list[StrategyInfo]
    enabled_count: int
    total_count: int
    latest_selection: LatestSelectionSummary | None = None
    latest_backtest: LatestBacktestSummary | None = None
    # Feature #14: 数据过期标志
    data_outdated: bool = False
    data_outdated_days: int = 0
