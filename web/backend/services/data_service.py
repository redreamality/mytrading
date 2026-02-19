# ABOUTME: 数据同步状态管理服务，通过文件锁和进程内标志检测同步状态，支持后台异步触发全量同步。
"""数据同步状态管理服务。

通过文件锁检测是否有同步进程在运行。
Feature #86: POST /api/data/sync 触发全量数据同步。
Feature #87: 同步进度阶段和耗时跟踪。
Feature #88: 同步完成后刷新 data_status.json 缓存。
Feature #91: 网络错误分类和失败原因记录。
Feature #92: 进程重启后通过文件锁恢复同步状态。
"""
from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from typing import Any

from web.backend.exceptions import ConflictError
from web.backend.schemas.data import SyncTriggerResponse

logger = logging.getLogger(__name__)

# Feature #87: 增强版进程内同步状态
_sync_state: dict[str, Any] = {
    "is_syncing": False,
    "stage": None,
    "start_time": None,
    "error": None,
    "failed_reason": None,
}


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
    return _sync_state["is_syncing"]


def set_sync_status(syncing: bool) -> None:
    """设置进程内同步状态标志。"""
    _sync_state["is_syncing"] = syncing
    if not syncing:
        _sync_state["stage"] = None
        _sync_state["start_time"] = None


def get_sync_status_detail() -> dict[str, Any]:
    """Feature #87/#92: 获取详细同步状态。

    Returns:
        包含 is_syncing, stage, elapsed_seconds, error, failed_reason 的字典
    """
    state = _sync_state.copy()
    # Feature #92: 检查文件锁恢复状态
    if not state["is_syncing"] and _get_sync_lock_path().exists():
        state["is_syncing"] = True
        state["stage"] = "恢复中..."
    if state["is_syncing"] and state["start_time"]:
        state["elapsed_seconds"] = round(time.time() - state["start_time"], 1)
    else:
        state["elapsed_seconds"] = 0.0
    return state


def set_sync_stage(stage: str) -> None:
    """Feature #87: 更新同步阶段。

    Args:
        stage: 当前阶段描述文本
    """
    _sync_state["stage"] = stage


def _run_sync_blocking() -> None:
    """同步阻塞函数（在线程中执行）。

    Feature #87: 更新同步阶段。
    尝试导入 scheduler 并执行同步；如果 scheduler 不可用则跳过。
    """
    set_sync_stage("正在初始化同步引擎...")
    try:
        from mytrading.scheduler import run_sync  # type: ignore[import-untyped]

        set_sync_stage("正在同步数据...")
        run_sync()
        set_sync_stage("同步完成")
    except ImportError:
        logger.warning("scheduler 模块不可用，跳过数据同步")
        set_sync_stage("已跳过（模块不可用）")
    except Exception:
        logger.exception("数据同步执行失败")
        raise


def _classify_error(e: Exception) -> str:
    """Feature #91: 分类网络错误，返回用户友好的失败原因。

    Args:
        e: 捕获的异常

    Returns:
        用户友好的错误描述
    """
    error_str = str(e).lower()
    if any(kw in error_str for kw in (
        "connection", "timeout", "network", "dns", "socket",
    )):
        return "网络连接失败，请检查网络设置"
    return f"同步失败: {e}"


def _refresh_data_status_cache() -> None:
    """Feature #88: 同步完成后刷新 data_status.json 缓存。"""
    try:
        from web.backend.services.dashboard_service import refresh_data_status_cache

        project_root = _get_project_root()
        refresh_data_status_cache(project_root / "data")
    except ImportError:
        logger.warning("dashboard_service 不可用，跳过缓存刷新")
    except Exception:
        logger.exception("刷新数据状态缓存失败")


async def _background_sync() -> None:
    """后台同步任务：在线程中执行同步，完成后重置标志。

    Feature #87: 记录开始时间。
    Feature #88: 完成后刷新缓存。
    Feature #91: 捕获并记录错误。
    """
    try:
        _sync_state["start_time"] = time.time()
        _sync_state["error"] = None
        _sync_state["failed_reason"] = None
        await asyncio.to_thread(_run_sync_blocking)
    except Exception as e:
        # Feature #91: 记录错误信息
        _sync_state["error"] = str(e)
        _sync_state["failed_reason"] = _classify_error(e)
        logger.exception("后台同步任务异常: %s", e)
    finally:
        set_sync_status(False)
        logger.info("数据同步任务完成")
        # Feature #88: 触发缓存刷新
        _refresh_data_status_cache()


async def start_data_sync() -> SyncTriggerResponse:
    """触发全量数据同步。

    Feature #86: POST /api/data/sync 触发全量数据同步。

    1. 检查 is_syncing() → True 时抛 ConflictError("SYNC_RUNNING")
    2. 设置 _sync_state["is_syncing"] = True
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
