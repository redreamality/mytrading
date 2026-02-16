"""选股模块请求/响应模型。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class StrategyOption(BaseModel):
    """策略选项，供前端选股页面展示。"""
    name: str
    description: str
    enabled: bool


class SelectionRunRequest(BaseModel):
    """POST /api/selection/run 请求体。"""
    strategies: list[str] = Field(..., min_length=1, description="策略名称列表")
    date: str = Field(default="today", description="选股日期 (YYYY-MM-DD / YYYYMMDD / today)")
    adjust: str = Field(default="qfq", description="复权方式: qfq / hfq / none")


class StockPick(BaseModel):
    """选中的单只股票。"""
    code: str
    name: str = ""
    close: float | None = None
    change_pct: float | None = None


class SelectionResultItem(BaseModel):
    """单个策略的选股结果。"""
    strategy: str
    date: str
    stocks: list[StockPick]
    total_stocks: int
    elapsed_seconds: float


class SelectionRunResponse(BaseModel):
    """POST /api/selection/run 响应。"""
    results: list[SelectionResultItem]
    date_adjusted: bool = False
    original_date: str | None = None
    adjusted_date: str | None = None


class SelectionHistoryItem(BaseModel):
    """选股历史列表项。"""
    id: str
    strategy: str
    date: str
    stock_count: int
    elapsed_seconds: float | None = None
    created_at: str | None = None


class SelectionDetailResponse(BaseModel):
    """选股详情响应。"""
    strategy: str
    date: str
    picks: list[str]
    total_stocks: int
    elapsed_seconds: float
