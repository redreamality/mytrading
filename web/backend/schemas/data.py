# ABOUTME: 数据管理 API 的 Pydantic 响应模型，包括同步状态、数据类型状态项和同步触发响应。
"""数据同步状态响应模型。

Feature #82: 数据状态查询
Feature #86: 数据同步触发
"""
from __future__ import annotations

from pydantic import BaseModel


class SyncStatusResponse(BaseModel):
    """数据同步状态。"""

    is_syncing: bool = False
    message: str = ""


class DataStatusItem(BaseModel):
    """单个数据类型的同步状态。"""

    synced: bool = False
    count: int = 0
    latest_date: str | None = None


class SyncTriggerResponse(BaseModel):
    """POST /api/data/sync 响应。

    Feature #86: 触发全量数据同步。
    """

    started: bool
    message: str


class DataStatusResponse(BaseModel):
    """Feature #82: GET /api/data/status 响应 — 各数据类型同步状态。"""

    kline: DataStatusItem = DataStatusItem()
    weekly: DataStatusItem = DataStatusItem()
    index: DataStatusItem = DataStatusItem()
    financial: DataStatusItem = DataStatusItem()
    sector: DataStatusItem = DataStatusItem()
    mktcap: DataStatusItem = DataStatusItem()
    latest_trading_date: str | None = None
