# ABOUTME: 策略配置服务层，读取 configs/strategies.json 返回策略列表，并根据参数值自动推断参数 schema。
"""策略配置服务。

读取 configs/strategies.json 返回所有策略配置。
Feature #74: 策略列表 API
Feature #76: 策略参数 Schema API
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path

from web.backend.exceptions import NotFoundError
from web.backend.schemas.strategy import (
    StrategyConfigItem,
    StrategyParamSchema,
    StrategySchemaResponse,
    StrategyUpdateRequest,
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


def update_strategy(name: str, update: StrategyUpdateRequest) -> StrategyConfigItem:
    """更新策略配置并写回 strategies.json。

    Feature #78: PUT /api/strategies/{name} 保存策略配置。

    1. 读取当前 strategies.json
    2. 验证策略名存在 → 不存在抛 NotFoundError
    3. 合并更新（enabled 覆盖，params 合并）
    4. 原子写入 JSON 文件（临时文件 + rename）
    5. 返回更新后的 StrategyConfigItem

    Args:
        name: 策略名称
        update: 更新请求体

    Returns:
        更新后的策略配置项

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

    # 合并 enabled
    if update.enabled is not None:
        cfg["enabled"] = update.enabled

    # 合并 params（保留未传入的 key）
    if update.params is not None:
        existing_params = cfg.get("params", {})
        existing_params.update(update.params)
        cfg["params"] = existing_params

    raw[name] = cfg

    # 原子写入：先写临时文件再 rename
    dir_path = config_path.parent
    fd, tmp_path = tempfile.mkstemp(dir=str(dir_path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(raw, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, str(config_path))
    except Exception:
        # 清理临时文件
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise

    logger.info("策略 '%s' 配置已更新", name)
    return StrategyConfigItem(
        name=name,
        description=cfg.get("description", ""),
        enabled=cfg.get("enabled", True),
        params=cfg.get("params", {}),
    )
