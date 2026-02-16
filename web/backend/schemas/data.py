"""数据同步状态响应模型。"""
from __future__ import annotations

from pydantic import BaseModel


class SyncStatusResponse(BaseModel):
    """数据同步状态。"""

    is_syncing: bool = False
    message: str = ""
