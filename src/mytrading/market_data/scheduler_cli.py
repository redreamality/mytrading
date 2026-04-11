# ABOUTME: 数据同步 CLI 入口，解析命令行参数并启动同步流程。
"""CLI entry point for the data sync scheduler."""
from __future__ import annotations

import argparse
from pathlib import Path

from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_blacklist import load_blacklist
from mytrading.market_data.scheduler_config import SyncConfig
from mytrading.market_data.scheduler_failures import load_failed_codes


def main() -> int:
    """One-click data sync entry point with parallel execution."""
    from mytrading.market_data.scheduler import (
        ALL_TASKS, DAILY_TASKS, QUARTERLY_TASKS, WEEKLY_TASKS,
        run_sync, run_sync_parallel,
    )

    parser = argparse.ArgumentParser(
        prog="scheduler",
        description="Market data sync scheduler with parallel execution.",
    )
    parser.add_argument("--tasks", default="all",
                        choices=["daily", "weekly", "quarterly", "all"])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--start", default="2019-01-01")
    parser.add_argument("--end", default="today")
    parser.add_argument("--min-mktcap", type=float, default=5e9)
    parser.add_argument("--force-refresh", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--sequential", action="store_true")
    parser.add_argument("--data-root", default="")
    parser.add_argument("--max-retry-rounds", type=int, default=3)
    parser.add_argument("--no-blacklist", action="store_true")
    parser.add_argument("--no-retry-failed-first", action="store_true")
    parser.add_argument("--retry-failed-only", action="store_true")

    args = parser.parse_args()

    from mytrading.market_data.paths import MarketDataPaths, default_data_root

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    task_map = {
        "daily": DAILY_TASKS, "weekly": WEEKLY_TASKS,
        "quarterly": QUARTERLY_TASKS, "all": ALL_TASKS,
    }
    tasks = list(task_map[args.tasks])

    config = SyncConfig(
        start_date=args.start, end_date=args.end, min_mktcap=args.min_mktcap,
        force_refresh=args.force_refresh, dry_run=args.dry_run,
        max_retry_rounds=args.max_retry_rounds,
        use_blacklist=not args.no_blacklist,
        retry_failed_first=not args.no_retry_failed_first,
        auto_update_blacklist=not args.no_blacklist,
    )

    blacklist = load_blacklist(paths)
    failed_codes = load_failed_codes(paths)

    print("=" * 60)
    print("Market Data Sync")
    print("=" * 60)
    print(f"Data root: {data_root}")
    print(f"Tasks: {tasks}")
    print(f"Mode: {'sequential' if args.sequential else f'parallel (workers={args.workers})'}")
    print(f"Date range: {args.start} ~ {args.end}")
    print(f"Min market cap: {args.min_mktcap:,.0f}")
    print(f"Blacklist: {len(blacklist)} stocks" + (" (disabled)" if args.no_blacklist else ""))
    print(f"Previously failed: {len(failed_codes)} stocks")
    print(f"Max retry rounds: {args.max_retry_rounds}")
    if args.dry_run:
        print("[DRY RUN MODE]")
    if args.retry_failed_only:
        print("[RETRY FAILED ONLY MODE]")
    print("=" * 60)

    if args.sequential:
        report = run_sync(paths, prov, config, tasks)
    else:
        report = run_sync_parallel(paths, prov, config, tasks, max_workers=args.workers)

    print()
    print("=" * 60)
    print(report.summary())

    final_failed = load_failed_codes(paths)
    if final_failed:
        print(f"\nRemaining failed stocks: {len(final_failed)}")
        print(f"  (saved to {paths.data_root / 'failed_stocks.txt'})")

    print("=" * 60)

    failed_count = sum(1 for r in report.results if not r.success)
    return 1 if failed_count > 0 else 0
