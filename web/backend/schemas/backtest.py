"""回测 API 请求/响应模型。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class BacktestRunRequest(BaseModel):
    """POST /api/backtest/run 请求体。"""

    strategy: str
    start_date: str
    end_date: str
    initial_capital: float = Field(default=100000.0, gt=0)
    max_positions: int = Field(default=5, ge=1)
    position_size: float = Field(default=0.2, gt=0, le=1)
    holding_days: int = Field(default=5, ge=1)
    stop_loss: float | None = None
    take_profit: float | None = None
    strategy_params: dict[str, Any] | None = None


class BacktestTaskResponse(BaseModel):
    """POST /api/backtest/run 响应。"""

    task_id: str
    status: str  # "pending" | "running" | "completed" | "failed"


class BacktestStatusEvent(BaseModel):
    """SSE 推送的回测状态事件。"""

    status: str  # "running" | "completed" | "failed"
    elapsed_seconds: float = 0.0
    progress: str | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
