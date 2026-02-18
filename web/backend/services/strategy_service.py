# ABOUTME: 策略配置服务层，读取 configs/strategies.json 返回策略列表，并根据参数值自动推断参数 schema。
"""策略配置服务。

读取 configs/strategies.json 返回所有策略配置。
Feature #74: 策略列表 API
Feature #76: 策略参数 Schema API
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from web.backend.exceptions import NotFoundError
from web.backend.schemas.strategy import (
    StrategyConfigItem,
    StrategyParamSchema,
    StrategySchemaResponse,
)

logger = logging.getLogger(__name__)


def _get_project_root() -> Path:
    """获取项目根目录（web/backend/services/ 向上 3 级）。"""
    return Path(__file__).resolve().parents[3]


def get_all_strategies() -> list[StrategyConfigItem]:
    """读取 configs/strategies.json 返回所有策略配置。

    Feature #74: GET /api/strategies 返回所有策略配置，
    与 configs/strategies.json 一致。
    """
    config_path = _get_project_root() / "configs" / "strategies.json"
    if not config_path.exists():
        logger.warning("strategies.json 不存在: %s", config_path)
        return []

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        return [
            StrategyConfigItem(
                name=name,
                description=cfg.get("description", ""),
                enabled=cfg.get("enabled", True),
                params=cfg.get("params", {}),
            )
            for name, cfg in raw.items()
        ]
    except Exception:
        logger.exception("加载策略配置失败")
        return []


def _infer_param_schema(name: str, value: object) -> StrategyParamSchema | None:
    """根据参数值推断 schema 类型。

    - int → type="int", step=1
    - float → type="float", step=0.01 或 0.1
    - bool → type="bool"
    - dict/其他 → 跳过（返回 None）
    """
    if isinstance(value, bool):
        return StrategyParamSchema(name=name, type="bool", default=value)
    if isinstance(value, int):
        return StrategyParamSchema(name=name, type="int", default=value, step=1)
    if isinstance(value, float):
        # 小数位多的用 0.01，其他用 0.1
        step = 0.01 if abs(value) < 1 else 0.1
        return StrategyParamSchema(name=name, type="float", default=value, step=step)
    # dict 等复杂类型跳过
    return None


def get_strategy_schema(name: str) -> StrategySchemaResponse:
    """根据策略名称返回参数 schema。

    从 configs/strategies.json 读取参数，
    根据参数值类型推断 schema。

    Raises:
        NotFoundError: 策略名不存在
    """
    config_path = _get_project_root() / "configs" / "strategies.json"
    if not config_path.exists():
        raise NotFoundError(message="策略配置文件不存在")

    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if name not in raw:
        raise NotFoundError(message=f"策略 '{name}' 不存在", detail=name)

    cfg = raw[name]
    params_raw = cfg.get("params", {})
    params: list[StrategyParamSchema] = []
    for param_name, param_value in params_raw.items():
        schema = _infer_param_schema(param_name, param_value)
        if schema is not None:
            params.append(schema)

    return StrategySchemaResponse(
        name=name,
        description=cfg.get("description", ""),
        params=params,
    )
