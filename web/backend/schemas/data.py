# ABOUTME: 数据管理 API 的 Pydantic 响应模型，包括同步状态、数据类型状态项和同步触发响应。
"""数据同步状态响应模型。

Feature #82: 数据状态查询
Feature #86: 数据同步触发
Feature #87: 同步进度显示
Feature #91: 网络错误信息
Feature #92: 状态恢复
"""
from __future__ import annotations

from pydantic import BaseModel


class SyncStatusResponse(BaseModel):
    """数据同步状态（增强版）。

    Feature #87: 新增 stage、elapsed_seconds 字段。
    Feature #91: 新增 error、failed_reason 字段。
    Feature #92: 支持进程重启后状态恢复。

    Attributes:
        is_syncing: 是否正在同步
        message: 状态消息
        stage: 当前同步阶段名称
        elapsed_seconds: 已耗时秒数
        error: 错误信息（同步失败时有值）
        failed_reason: 用户友好的失败原因描述
    """

    is_syncing: bool = False
    message: str = ""
    stage: str | None = None
    elapsed_seconds: float = 0.0
    error: str | None = None
    failed_reason: str | None = None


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
