"""选股 API 路由。"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from web.backend.schemas.selection import (
    SelectionRunRequest,
    SelectionRunResponse,
    StrategyOption,
)
from web.backend.services.selection_service import (
    get_strategy_options,
    run_selection,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/selection", tags=["selection"])


@router.get("/strategies", response_model=list[StrategyOption])
async def list_strategies() -> list[StrategyOption]:
    """获取可用策略列表，含启用状态和描述。

    供选股页面 Feature #20 使用。
    """
    return get_strategy_options()


@router.post("/run", response_model=SelectionRunResponse)
async def run_selection_api(request: SelectionRunRequest) -> SelectionRunResponse:
    """执行选股。

    Feature #24: 执行选股正常流程
    Feature #27: 结果自动持久化到 output/selection/
    """
    try:
        results = run_selection(request)
        return SelectionRunResponse(results=results)
    except FileNotFoundError as e:
        raise HTTPException(status_code=400, detail=f"数据文件未找到: {e}")
    except KeyError as e:
        raise HTTPException(status_code=400, detail=f"策略不存在: {e}")
    except Exception as e:
        logger.exception("选股执行失败")
        raise HTTPException(status_code=500, detail=f"选股执行失败: {e}")
