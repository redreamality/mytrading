"""策略配置服务。

读取 configs/strategies.json 返回所有策略配置。
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from web.backend.schemas.strategy import StrategyConfigItem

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
