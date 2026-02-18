"""回测 API 路由。"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from web.backend.schemas.backtest import (
    BacktestRunRequest,
    BacktestTaskResponse,
)
from web.backend.services.backtest_service import (
    get_task_status,
    submit_backtest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/backtest", tags=["backtest"])


@router.post("/run", response_model=BacktestTaskResponse)
async def run_backtest_api(request: BacktestRunRequest) -> BacktestTaskResponse:
    """Feature #49: 提交回测任务返回 task_id。

    Feature #52: 同一时间最多 1 个回测任务，重复提交返回 HTTP 409。
    Feature #55: 数据同步期间拒绝提交，返回 HTTP 409。
    """
    task_id = await submit_backtest(request)
    return BacktestTaskResponse(task_id=task_id, status="pending")


@router.get("/status/{task_id}")
async def backtest_status_sse(task_id: str) -> EventSourceResponse:
    """Feature #50: 通过 SSE 推送回测任务状态。"""
    # 在创建 SSE 流之前先验证任务是否存在
    # 这样 NotFoundError 可以被全局异常处理器捕获并返回 404
    await get_task_status(task_id)

    async def event_generator():
        while True:
            status = await get_task_status(task_id)
            yield {
                "event": "status",
                "data": status.model_dump_json(),
            }
            if status.status in ("completed", "failed"):
                break
            await asyncio.sleep(1)

    return EventSourceResponse(event_generator())
