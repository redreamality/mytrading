# ABOUTME: 数据同步状态管理服务，通过文件锁和进程内标志检测同步状态，支持后台异步触发全量同步。
"""数据同步状态管理服务。

通过文件锁检测是否有同步进程在运行。
Feature #86: POST /api/data/sync 触发全量数据同步。
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from web.backend.exceptions import ConflictError
from web.backend.schemas.data import SyncTriggerResponse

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


def _run_sync_blocking() -> None:
    """同步阻塞函数（在线程中执行）。

    尝试导入 scheduler 并执行同步；如果 scheduler 不可用则跳过。
    """
    try:
        from mytrading.scheduler import run_sync  # type: ignore[import-untyped]

        run_sync()
    except ImportError:
        logger.warning("scheduler 模块不可用，跳过数据同步")
    except Exception:
        logger.exception("数据同步执行失败")


async def _background_sync() -> None:
    """后台同步任务：在线程中执行同步，完成后重置标志。"""
    try:
        await asyncio.to_thread(_run_sync_blocking)
    finally:
        set_sync_status(False)
        logger.info("数据同步任务完成")


async def start_data_sync() -> SyncTriggerResponse:
    """触发全量数据同步。

    Feature #86: POST /api/data/sync 触发全量数据同步。

    1. 检查 is_syncing() → True 时抛 ConflictError("SYNC_RUNNING")
    2. 设置 _sync_in_progress = True
    3. asyncio.create_task() 启动后台同步
    4. 返回 SyncTriggerResponse(started=True)

    Raises:
        ConflictError: 已有同步任务在运行
    """
    if is_syncing():
        raise ConflictError(
            code="SYNC_RUNNING",
            message="数据同步正在进行中",
        )

    set_sync_status(True)
    asyncio.create_task(_background_sync())
    logger.info("数据同步已触发")

    return SyncTriggerResponse(
        started=True,
        message="数据同步已启动",
    )
