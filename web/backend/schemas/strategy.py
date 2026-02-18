"""策略配置 API 响应模型。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class StrategyConfigItem(BaseModel):
    """策略配置项（含完整参数）。"""

    name: str
    description: str
    enabled: bool
    params: dict[str, Any]


class StrategyParamSchema(BaseModel):
    """单个策略参数的 schema 定义。"""

    name: str
    type: str  # "float" | "int" | "bool"
    default: Any
    description: str = ""
    min: float | None = None
    max: float | None = None
    step: float | None = None


class StrategySchemaResponse(BaseModel):
    """GET /api/strategies/{name}/schema 响应。"""

    name: str
    description: str
    params: list[StrategyParamSchema]
