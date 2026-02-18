"""策略配置 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter

from web.backend.schemas.strategy import (
    StrategyConfigItem,
    StrategySchemaResponse,
    StrategyUpdateRequest,
)
from web.backend.services.strategy_service import (
    get_all_strategies,
    get_strategy_schema,
    update_strategy,
)

router = APIRouter(tags=["strategy"])


@router.get("/api/strategies", response_model=list[StrategyConfigItem])
async def list_strategies() -> list[StrategyConfigItem]:
    """Feature #74: 返回所有策略配置，与 configs/strategies.json 一致。"""
    return get_all_strategies()


@router.put("/api/strategies/{name}", response_model=StrategyConfigItem)
async def update_strategy_api(
    name: str, request: StrategyUpdateRequest,
) -> StrategyConfigItem:
    """Feature #78: 保存策略配置，JSON 文件正确更新。"""
    return update_strategy(name, request)


@router.get("/api/strategies/{name}/schema", response_model=StrategySchemaResponse)
async def get_strategy_schema_api(name: str) -> StrategySchemaResponse:
    """Feature #76: 返回策略参数 schema 定义。"""
    return get_strategy_schema(name)
