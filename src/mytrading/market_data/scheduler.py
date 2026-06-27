# ABOUTME: 数据同步编排器，管理多阶段并行执行流程和 CLI 入口。
"""Data sync scheduler — orchestrates sync tasks across phases.

Usage:
    uv run python -m mytrading data sync [--daily] [--weekly] [--quarterly] [--all]
    uv run python -m mytrading.market_data.scheduler  # One-click run
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from mytrading.market_data.network import _force_disable_proxies
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso

# Re-export public API so existing imports keep working
from mytrading.market_data.scheduler_blacklist import (  # noqa: F401
    detect_delisted_stocks,
    load_blacklist,
    save_blacklist,
)
from mytrading.market_data.scheduler_config import (  # noqa: F401
    TASK_DISPLAY_NAMES,
    SyncConfig,
    SyncProgressUpdate,
    SyncReport,
    SyncResult,
    SyncTask,
    _format_phase_stage,
)
from mytrading.market_data.scheduler_failures import (  # noqa: F401
    load_failed_codes,
    remove_successful_from_failed,
    save_failed_codes,
)
from mytrading.market_data.sync_active_market_value import sync_active_market_value  # noqa: F401
from mytrading.market_data.sync_financial import sync_financial  # noqa: F401
from mytrading.market_data.sync_index import sync_index  # noqa: F401
from mytrading.market_data.sync_kline import sync_kline  # noqa: F401
from mytrading.market_data.sync_mktcap import sync_mktcap  # noqa: F401
from mytrading.market_data.sync_sector import sync_sector_list  # noqa: F401
from mytrading.market_data.sync_weekly import sync_weekly  # noqa: F401
from mytrading.market_data.scheduler_cli import main  # noqa: F401

_force_disable_proxies()

# Predefined task groups
DAILY_TASKS: list[SyncTask] = ["mktcap", "kline", "index", "active_market_value"]
WEEKLY_TASKS: list[SyncTask] = ["weekly", "sector_list"]
QUARTERLY_TASKS: list[SyncTask] = ["financial"]
ALL_TASKS: list[SyncTask] = ["mktcap", "kline", "index", "active_market_value", "weekly", "financial", "sector_list"]

# Execution phases
PHASE1_TASKS: list[SyncTask] = ["mktcap"]
PHASE2_PARALLEL_TASKS: list[SyncTask] = ["kline", "index", "active_market_value", "financial", "sector_list"]
PHASE3_TASKS: list[SyncTask] = ["weekly"]

_TASK_FUNCS: dict[SyncTask, Callable] = {
    "mktcap": sync_mktcap,
    "kline": sync_kline,
    "index": sync_index,
    "active_market_value": sync_active_market_value,
    "weekly": sync_weekly,
    "financial": sync_financial,
    "sector_list": sync_sector_list,
}


def _get_task_func(task: SyncTask) -> Callable:
    """Get the sync function for a task."""
    return _TASK_FUNCS[task]


def _run_task_in_process(
    task: SyncTask,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    """模块级函数，供 ProcessPoolExecutor 调用（Windows spawn 要求可 pickle）。"""
    if config.dry_run:
        return SyncResult(task=task, success=True, message="[DRY RUN] skipped")
    try:
        return _get_task_func(task)(paths, prov, config)
    except Exception as e:
        return SyncResult(task=task, success=False, message=f"Error: {e}")


def run_sync(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
    tasks: list[SyncTask] | None = None,
) -> SyncReport:
    """Run data sync for specified tasks (sequential execution)."""
    report = SyncReport()
    if tasks is None:
        tasks = ["mktcap", "kline", "index"]
    for task in tasks:
        if config.dry_run:
            report.add(SyncResult(task=task, success=True, message="[DRY RUN] skipped"))
            continue
        func = _TASK_FUNCS.get(task)
        if func:
            report.add(func(paths, prov, config))
        else:
            report.add(SyncResult(task=task, success=False, message=f"Unknown task: {task}"))
    report.finished_at = utc_now_iso()
    return report


def run_sync_parallel(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
    tasks: list[SyncTask] | None = None,
    max_workers: int = 4,
    progress_callback: Callable[[SyncProgressUpdate], None] | None = None,
) -> SyncReport:
    """Run data sync with parallel execution for independent tasks."""
    report = SyncReport()
    if tasks is None:
        tasks = list(ALL_TASKS)

    phase1 = [t for t in PHASE1_TASKS if t in tasks]
    phase2 = [t for t in PHASE2_PARALLEL_TASKS if t in tasks]
    phase3 = [t for t in PHASE3_TASKS if t in tasks]

    def emit(update: SyncProgressUpdate) -> None:
        if progress_callback:
            progress_callback(update)

    def run_task(task: SyncTask) -> SyncResult:
        emit(SyncProgressUpdate(event="task_started", task=task))
        if config.dry_run:
            r = SyncResult(task=task, success=True, message="[DRY RUN] skipped")
            emit(SyncProgressUpdate(event="task_finished", task=task, result=r))
            return r
        try:
            r = _get_task_func(task)(paths, prov, config)
        except Exception as e:
            r = SyncResult(task=task, success=False, message=f"Error: {e}")
        emit(SyncProgressUpdate(event="task_finished", task=task, result=r))
        return r

    if phase1:
        print(f"[Phase 1] Running prerequisite tasks: {phase1}")
        emit(SyncProgressUpdate(event="phase_started", stage=_format_phase_stage(1, phase1)))
        for task in phase1:
            result = run_task(task)
            report.add(result)
            print(f"  [{task}] {'OK' if result.success else 'FAILED'}: {result.message}")

    if phase2:
        print(f"[Phase 2] Running parallel tasks: {phase2} (workers={max_workers})")
        emit(SyncProgressUpdate(event="phase_started", stage=_format_phase_stage(2, phase2)))
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            fmap = {
                executor.submit(_run_task_in_process, t, paths, prov, config): t
                for t in phase2
            }
            for future in as_completed(fmap):
                task = fmap[future]
                try:
                    result = future.result()
                except Exception as e:
                    result = SyncResult(task=task, success=False, message=f"Exception: {e}")
                report.add(result)
                print(f"  [{task}] {'OK' if result.success else 'FAILED'}: {result.message}")

    if phase3:
        print(f"[Phase 3] Running dependent tasks: {phase3}")
        emit(SyncProgressUpdate(event="phase_started", stage=_format_phase_stage(3, phase3)))
        for task in phase3:
            result = run_task(task)
            report.add(result)
            print(f"  [{task}] {'OK' if result.success else 'FAILED'}: {result.message}")

    report.finished_at = utc_now_iso()
    return report


if __name__ == "__main__":
    import sys
    sys.exit(main())
