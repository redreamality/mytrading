# ABOUTME: 数据同步子命令（sync）
"""数据同步 CLI 子命令执行逻辑。"""
from __future__ import annotations

import argparse
from pathlib import Path

from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.market_data.provenance import ProvenanceStore


def add_sync_args(data_sub: argparse._SubParsersAction) -> None:
    """注册 sync 子命令参数。"""
    sy = data_sub.add_parser("sync", help="Sync data with recommended update frequencies.")
    sy.add_argument("--daily", action="store_true", help="Run daily tasks (mktcap, kline, index, active_market_value).")
    sy.add_argument("--weekly", action="store_true", help="Run weekly tasks (weekly kline, sector lists).")
    sy.add_argument("--quarterly", action="store_true", help="Run quarterly tasks (financial reports).")
    sy.add_argument(
        "--ths-quarterly", action="store_true",
        help="Run akshare THS 单季财报本地化 to data/financial_quarterly/.",
    )
    sy.add_argument("--all", action="store_true", help="Run all tasks.")
    sy.add_argument("--ths-rate-limit", type=float, default=2.0,
                    help="THS quarterly sync rate limit seconds per stock.")
    sy.add_argument("--ths-limit", type=int, default=None,
                    help="THS quarterly sync: process only first N stocks (testing).")
    sy.add_argument("--start", default="2019-01-01", help="Start date for kline/index data.")
    sy.add_argument("--end", default="today", help="End date for kline/index data.")
    sy.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    sy.add_argument("--workers", type=int, default=3, help="Concurrency for kline fetch.")
    sy.add_argument("--min-mktcap", type=float, default=5e9, help="Min market cap for stock filtering.")
    sy.add_argument("--force-refresh", action="store_true", help="Force refresh all data.")
    sy.add_argument(
        "--allow-active-market-failure",
        action="store_true",
        help="允许仅 0AMV 抓取失败时继续后续定时任务。",
    )
    sy.add_argument("--dry-run", action="store_true", help="Show what would be done without executing.")
    sy.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )


def run_sync(args: argparse.Namespace) -> int:
    """执行 sync 子命令。"""
    from mytrading.market_data.scheduler import (
        SyncConfig,
        run_sync as _run_sync,
        DAILY_TASKS,
        WEEKLY_TASKS,
        QUARTERLY_TASKS,
        ALL_TASKS,
    )

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    if getattr(args, "ths_quarterly", False):
        return _run_ths_quarterly(paths, args)

    # Determine which tasks to run
    tasks = []
    if args.all:
        tasks = list(ALL_TASKS)
    else:
        if args.daily:
            tasks.extend(DAILY_TASKS)
        if args.weekly:
            tasks.extend(WEEKLY_TASKS)
        if args.quarterly:
            tasks.extend(QUARTERLY_TASKS)

    # Default to daily if nothing specified
    if not tasks:
        tasks = list(DAILY_TASKS)

    # Remove duplicates while preserving order
    seen: set[str] = set()
    unique_tasks: list[str] = []
    for t in tasks:
        if t not in seen:
            seen.add(t)
            unique_tasks.append(t)
    tasks = unique_tasks

    config = SyncConfig(
        start_date=args.start,
        end_date=args.end,
        adjust=args.adjust,
        workers=int(args.workers),
        min_mktcap=float(args.min_mktcap),
        force_refresh=bool(args.force_refresh),
        dry_run=bool(args.dry_run),
    )

    print(f"Running sync tasks: {tasks}")
    if args.dry_run:
        print("[DRY RUN MODE]")

    report = _run_sync(paths, prov, config, tasks)
    print(report.summary())
    print(f"data_root={data_root}")

    # Return non-zero if any task failed
    failed_results = [r for r in report.results if not r.success]
    if getattr(args, "allow_active_market_failure", False):
        failed_results = [r for r in failed_results if r.task != "active_market_value"]
    failed_count = len(failed_results)
    return 1 if failed_count > 0 else 0


def _run_ths_quarterly(paths: MarketDataPaths, args: argparse.Namespace) -> int:
    from mytrading.market_data.sync_financial_quarterly import (
        sync_quarterly_financials_for_all,
    )
    print("[ths-quarterly] starting full-market akshare THS sync")
    stats = sync_quarterly_financials_for_all(
        paths,
        skip_existing=not args.force_refresh,
        rate_limit_seconds=args.ths_rate_limit,
        limit=args.ths_limit,
    )
    print(f"[ths-quarterly] DONE: {stats.as_dict()}")
    return 0 if stats.failed < stats.total else 1
