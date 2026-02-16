"""数据管理 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter

from web.backend.schemas.data import SyncStatusResponse
from web.backend.services.data_service import is_syncing

router = APIRouter(prefix="/api/data", tags=["data"])


@router.get("/sync-status", response_model=SyncStatusResponse)
async def get_sync_status() -> SyncStatusResponse:
    """获取当前数据同步状态。

    Feature #31: 选股页面需要知道同步是否在进行中。
    """
    syncing = is_syncing()
    return SyncStatusResponse(
        is_syncing=syncing,
        message="数据同步中，请等待同步完成后再执行选股" if syncing else "",
    )
