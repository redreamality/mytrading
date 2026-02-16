"""数据同步状态管理服务。

通过文件锁检测是否有同步进程在运行。
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# 进程内同步状态标志
_sync_in_progress: bool = False


def _get_project_root() -> Path:
    """获取项目根目录。"""
    return Path(__file__).resolve().parents[3]


def _get_sync_lock_path() -> Path:
    """获取同步锁文件路径。"""
    return _get_project_root() / "data" / "meta" / ".sync_lock"


def is_syncing() -> bool:
    """检查数据同步是否正在进行中。

    优先检查文件锁，其次检查进程内标志。
    """
    lock_path = _get_sync_lock_path()
    if lock_path.exists():
        return True
    return _sync_in_progress


def set_sync_status(syncing: bool) -> None:
    """设置进程内同步状态标志。"""
    global _sync_in_progress  # noqa: PLW0603
    _sync_in_progress = syncing
