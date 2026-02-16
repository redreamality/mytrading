"""Dashboard API 路由。"""
from __future__ import annotations

from fastapi import APIRouter

from web.backend.schemas.dashboard import DashboardOverviewResponse
from web.backend.services.dashboard_service import get_dashboard_overview

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
async def dashboard_overview() -> DashboardOverviewResponse:
    """Feature #10: 获取仪表板概览数据。

    返回数据状态、策略状态、最近选股/回测摘要。
    """
    return get_dashboard_overview()
