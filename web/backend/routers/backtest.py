# ABOUTME: 回测 API 路由模块，提供回测任务提交、SSE 状态推送、历史记录管理、结果详情查询和回测对比等端点。
"""回测 API 路由。

Feature #49: POST /api/backtest/run 提交回测任务
Feature #50: GET /api/backtest/status/{task_id} SSE 状态推送
Feature #56-58: GET /api/backtest/history 回测历史列表
Feature #59: DELETE /api/backtest/{result_id} 删除回测记录
Feature #62: GET /api/backtest/{result_id}/result 回测结果详情
Feature #69: POST /api/backtest/compare 回测结果对比
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Query
from sse_starlette.sse import EventSourceResponse

from web.backend.schemas.backtest import (
    BacktestCompareRequest,
    BacktestCompareResponse,
    BacktestHistoryResponse,
    BacktestHistoryItem,
    BacktestRunRequest,
    BacktestTaskResponse,
)
from web.backend.services.backtest_service import (
    compare_backtest_results,
    delete_backtest_record,
    get_backtest_history,
    get_backtest_result,
    get_task_status,
    submit_backtest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/backtest", tags=["backtest"])


@router.get("/history", response_model=BacktestHistoryResponse)
async def get_history(
    strategy: str | None = Query(default=None, description="按策略筛选"),
    sort_by: str = Query(default="generated_at", description="排序字段"),
    order: str = Query(default="desc", description="排序方向 asc/desc"),
) -> BacktestHistoryResponse:
    """Feature #56-58: 获取回测历史列表。

    Feature #57: 支持按策略名称筛选 (strategy query param)。
    Feature #58: 支持按执行时间排序（默认最新在前）。
    Feature #60: 空列表时返回 records=[], total=0。
    Feature #61: 损坏 JSON 标记 is_corrupted=True。
    """
    records_raw = get_backtest_history(
        strategy=strategy, sort_by=sort_by, order=order,
    )
    records = [BacktestHistoryItem(**r) for r in records_raw]
    return BacktestHistoryResponse(records=records, total=len(records))


@router.post("/compare", response_model=BacktestCompareResponse)
async def compare_backtest(request: BacktestCompareRequest) -> BacktestCompareResponse:
    """Feature #69: 对比 2~4 个回测结果。

    接受 2~4 个 result_id，返回每个结果的 metrics + equity_curve 用于对比展示。
    """
    data = compare_backtest_results(request.result_ids)
    return BacktestCompareResponse(**data)


@router.get("/{result_id}/result")
async def get_result_detail(result_id: str) -> dict:
    """Feature #62: 获取回测结果详情。

    返回完整回测结果，包含 metrics、trades、equity_curve。
    """
    result = get_backtest_result(result_id)
    return result


@router.delete("/{result_id}")
async def delete_record(result_id: str) -> dict:
    """Feature #59: 删除回测记录。"""
    delete_backtest_record(result_id)
    return {"deleted": True, "result_id": result_id}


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
