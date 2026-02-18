"""策略配置 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter

from web.backend.schemas.strategy import StrategyConfigItem
from web.backend.services.strategy_service import get_all_strategies

router = APIRouter(tags=["strategy"])


@router.get("/api/strategies", response_model=list[StrategyConfigItem])
async def list_strategies() -> list[StrategyConfigItem]:
    """Feature #74: 返回所有策略配置，与 configs/strategies.json 一致。"""
    return get_all_strategies()
