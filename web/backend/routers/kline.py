"""K 线 API 路由。

Feature #39: GET /api/kline/{code}
"""
from __future__ import annotations

from fastapi import APIRouter, Query

from web.backend.schemas.kline import KlineResponse
from web.backend.services.kline_service import get_kline_with_indicators

router = APIRouter(prefix="/api/kline", tags=["kline"])


@router.get("/{code}", response_model=KlineResponse)
async def get_kline(
    code: str,
    strategy: str | None = Query(None, description="策略名称，用于确定计算哪些指标"),
    days: int = Query(60, ge=1, le=365, description="返回的 K 线天数"),
) -> KlineResponse:
    """获取股票 K 线数据及技术指标。

    Feature #39: 接受 strategy 查询参数，后端计算并返回技术指标数据。
    """
    return get_kline_with_indicators(code, strategy=strategy, days=days)
