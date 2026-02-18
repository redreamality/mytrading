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
