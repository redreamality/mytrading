# ABOUTME: 策略配置相关的 Pydantic 响应模型，包括策略配置项、参数 schema 定义和 schema 响应。
"""策略配置 API 响应模型。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class StrategyConfigItem(BaseModel):
    """策略配置项（含完整参数）。

    对应 configs/strategies.json 中的单个策略条目。

    Attributes:
        name: 策略唯一标识名称，如 "bbi_kdj"
        description: 策略描述文本
        enabled: 是否启用
        params: 策略参数键值对
    """

    name: str
    description: str
    enabled: bool
    params: dict[str, Any]


class StrategyParamSchema(BaseModel):
    """单个策略参数的 schema 定义。

    由 strategy_service._infer_param_schema() 从参数值自动推断生成。

    Attributes:
        name: 参数名称
        type: 参数类型，取值 "float" / "int" / "bool"
        default: 当前默认值（来自 configs/strategies.json）
        description: 参数描述（预留字段，当前为空）
        min: 最小值约束（仅数值类型）
        max: 最大值约束（仅数值类型）
        step: 步进值（int→1, float→0.01 或 0.1）
    """

    name: str
    type: str  # "float" | "int" | "bool"
    default: Any
    description: str = ""
    min: float | None = None
    max: float | None = None
    step: float | None = None


class StrategyUpdateRequest(BaseModel):
    """PUT /api/strategies/{name} 请求体。

    Feature #78: 保存策略配置。
    仅传入需要更新的字段，None 表示不修改。

    Attributes:
        enabled: 是否启用（None 不修改）
        params: 参数键值对（None 不修改，传入时合并更新）
    """

    enabled: bool | None = None
    params: dict[str, Any] | None = None


class StrategySchemaResponse(BaseModel):
    """GET /api/strategies/{name}/schema 响应。

    包含策略基本信息和参数 schema 列表，前端高级参数面板据此渲染控件。

    Attributes:
        name: 策略名称
        description: 策略描述
        params: 参数 schema 列表（不含 dict 等复杂类型参数）
    """

    name: str
    description: str
    params: list[StrategyParamSchema]
