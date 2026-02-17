"""选股 API 路由。"""
from __future__ import annotations

import logging

from fastapi import APIRouter

from web.backend.exceptions import NotFoundError, ValidationError
from web.backend.schemas.selection import (
    SelectionDetailResponse,
    SelectionHistoryItem,
    SelectionRunRequest,
    SelectionRunResponse,
    StrategyOption,
)
from web.backend.services.selection_service import (
    get_selection_detail,
    get_selection_history,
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
    Feature #28: 90 天自动清理
    Feature #29: 非交易日自动回退
    """
    # FileNotFoundError / ValueError 等由全局处理器统一捕获（Feature #105/106）
    # KeyError 需要在路由层转为 ValidationError（Starlette 中间件限制）
    try:
        items, date_adjusted, original_date, adjusted_date = run_selection(request)
    except KeyError as e:
        raise ValidationError(message="策略不存在", detail=str(e))
    return SelectionRunResponse(
        results=items,
        date_adjusted=date_adjusted,
        original_date=original_date,
        adjusted_date=adjusted_date,
    )


@router.get("/history", response_model=list[SelectionHistoryItem])
async def list_selection_history() -> list[SelectionHistoryItem]:
    """获取选股历史记录列表。

    Feature #32: 返回选股历史，含 strategy/date/stock_count，按日期降序。
    """
    return get_selection_history()


@router.get("/{item_id:path}", response_model=SelectionDetailResponse)
async def get_selection_detail_api(item_id: str) -> SelectionDetailResponse:
    """获取某次选股的完整详细结果。

    Feature #33: item_id 格式为 {date_dir}/{strategy}。
    """
    result = get_selection_detail(item_id)
    if result is None:
        raise NotFoundError(message="选股记录不存在", detail=item_id)
    return result
