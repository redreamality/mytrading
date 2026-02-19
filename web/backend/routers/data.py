# ABOUTME: 数据管理 API 路由，提供同步状态查询、数据类型状态查询和触发全量同步端点。
"""数据管理 API 路由。

提供数据同步状态查询和各数据类型（kline/weekly/index/financial/sector/mktcap）
的同步状态信息。
Feature #82: 数据状态查询 API
Feature #86: 触发全量数据同步 API
"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

from web.backend.schemas.data import (
    DataStatusItem,
    DataStatusResponse,
    SyncStatusResponse,
    SyncTriggerResponse,
)
from web.backend.services.dashboard_service import (
    read_data_status_cache,
    get_latest_trading_date,
)
from web.backend.services.data_service import (
    get_sync_status_detail,
    is_syncing,
    start_data_sync,
)

router = APIRouter(prefix="/api/data", tags=["data"])


@router.get("/sync-status", response_model=SyncStatusResponse)
async def get_sync_status() -> SyncStatusResponse:
    """获取当前数据同步状态。

    Feature #31: 选股页面需要知道同步是否在进行中。
    Feature #87: 返回同步阶段和已耗时信息。
    Feature #91: 返回错误信息和失败原因。
    Feature #92: 支持进程重启后恢复状态。
    """
    status = get_sync_status_detail()
    return SyncStatusResponse(
        is_syncing=status["is_syncing"],
        message="数据同步中，请等待同步完成后再执行选股" if status["is_syncing"] else "",
        stage=status.get("stage"),
        elapsed_seconds=status.get("elapsed_seconds", 0.0),
        error=status.get("error"),
        failed_reason=status.get("failed_reason"),
    )


@router.post("/sync", response_model=SyncTriggerResponse)
async def trigger_data_sync() -> SyncTriggerResponse:
    """Feature #86: 触发全量数据同步。"""
    return await start_data_sync()


def _get_project_root() -> Path:
    """获取项目根目录。"""
    return Path(__file__).resolve().parents[3]


@router.get("/status", response_model=DataStatusResponse)
async def get_data_status() -> DataStatusResponse:
    """Feature #82: 返回各数据类型同步状态。

    返回 kline、weekly、index、financial、sector、mktcap 六种数据类型的
    同步状态（是否已同步、文件数量、最新数据日期），以及最近交易日信息。
    复用 dashboard_service 的缓存扫描逻辑。
    """
    data_root = _get_project_root() / "data"
    data_status = read_data_status_cache(data_root)
    latest_trading_date = get_latest_trading_date(data_status)

    # 将 dashboard 的 DataTypeStatus 转换为 data 模块的 DataStatusItem
    result = DataStatusResponse(latest_trading_date=latest_trading_date)
    for key in ("kline", "weekly", "index", "financial", "sector", "mktcap"):
        status = data_status.get(key)
        if status:
            item = DataStatusItem(
                synced=status.synced,
                count=status.count,
                latest_date=status.latest_date,
            )
        else:
            item = DataStatusItem()
        setattr(result, key, item)

    return result
