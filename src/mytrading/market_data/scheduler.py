# ABOUTME: 数据同步调度器，管理 mktcap/kline/index/weekly/financial/sector 六类数据的同步。
# 支持多阶段并行执行、黑名单过滤、失败重试和增量更新。
"""Data sync scheduler for controlling different fetch cycles.

Manages data fetching with appropriate frequencies:
- Daily: kline, index, mktcap
- Weekly: weekly kline, sector lists
- Quarterly: financial reports
- On-demand: sector constituents

Supports parallel execution of independent tasks for faster data fetching.

Optimization strategies (borrowed from StockTradebyZ/fetch_kline.py):
- Proxy disabling for direct network access
- Failed stocks tracking with persistent retry list
- Blacklist for delisted/problematic stocks
- Fast CSV date range detection (read first/last line only)
- Incremental update with truncate+append

Usage:
    uv run python -m mytrading data sync [--daily] [--weekly] [--quarterly] [--all]
    uv run python -m mytrading.market_data.scheduler  # One-click run
"""
from __future__ import annotations

import datetime as dt
import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


# ==================== Network Optimization ====================

from mytrading.market_data.network import _force_disable_proxies

# Apply on module load
_force_disable_proxies()


# ==================== Blacklist Management ====================

def load_blacklist(paths: MarketDataPaths) -> set[str]:
    """Load blacklisted stock codes (delisted, problematic stocks)."""
    blacklist_path = paths.data_root / "blacklist.json"
    try:
        if blacklist_path.exists():
            with open(blacklist_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                codes = data.get("codes", [])
                return {str(c).zfill(6) for c in codes}
    except Exception:
        pass
    return set()


def save_blacklist(paths: MarketDataPaths, codes: set[str], reason: str = "") -> None:
    """Save blacklisted stock codes."""
    blacklist_path = paths.data_root / "blacklist.json"
    try:
        data = {
            "codes": sorted(codes),
            "updated_at": utc_now_iso(),
            "reason": reason or "Delisted or problematic stocks",
        }
        with open(blacklist_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def detect_delisted_stocks(mktcap_df) -> list[str]:
    """Detect delisted stocks from mktcap DataFrame (name contains '退')."""
    import pandas as pd
    if mktcap_df is None or mktcap_df.empty:
        return []
    if "name" not in mktcap_df.columns or "code" not in mktcap_df.columns:
        return []
    mask = mktcap_df["name"].astype(str).str.contains("退", na=False)
    return mktcap_df.loc[mask, "code"].astype(str).str.zfill(6).tolist()


# ==================== Failed Stocks Tracking ====================

def load_failed_codes(paths: MarketDataPaths) -> list[str]:
    """Load previously failed stock codes for retry."""
    failed_path = paths.data_root / "failed_stocks.txt"
    if not failed_path.exists():
        return []
    codes = []
    try:
        with open(failed_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    codes.append(line)
    except Exception:
        pass
    return codes


def save_failed_codes(paths: MarketDataPaths, codes: list[str], reason: str = "") -> None:
    """Save failed stock codes for later retry."""
    if not codes:
        # Remove file if no failures
        failed_path = paths.data_root / "failed_stocks.txt"
        if failed_path.exists():
            failed_path.unlink()
        return

    failed_path = paths.data_root / "failed_stocks.txt"
    timestamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(failed_path, "w", encoding="utf-8") as f:
            f.write(f"# Failed stocks - Updated: {timestamp}\n")
            if reason:
                f.write(f"# Reason: {reason}\n")
            f.write(f"# Total: {len(codes)}\n")
            f.write("#" + "=" * 50 + "\n")
            for code in sorted(set(codes)):
                f.write(f"{code}\n")
    except Exception:
        pass


def remove_successful_from_failed(paths: MarketDataPaths, successful: list[str]) -> None:
    """Remove successfully processed codes from failed list."""
    if not successful:
        return
    current_failed = load_failed_codes(paths)
    if not current_failed:
        return
    remaining = [c for c in current_failed if c not in successful]
    save_failed_codes(paths, remaining, "After removing successful codes")


SyncTask = Literal["mktcap", "kline", "index", "weekly", "financial", "sector_list", "sector_constituents"]
ProgressEvent = Literal["phase_started", "task_started", "task_finished"]


@dataclass
class SyncConfig:
    """Configuration for data sync."""
    # Date range for kline/index
    start_date: str = "2019-01-01"
    end_date: str = "today"

    # Kline settings
    adjust: str = "qfq"
    workers: int = 3
    min_mktcap: float = 5e9
    max_mktcap: float = float("+inf")
    exclude_gem_star_bj: bool = False

    # Mktcap settings
    mktcap_max_age_days: int = 7

    # Financial settings
    financial_report_date: str = ""  # Empty = latest

    # Sector settings
    fetch_sector_constituents: bool = False  # Constituents are fetched on-demand

    # Control flags
    force_refresh: bool = False
    dry_run: bool = False

    # Retry settings (from StockTradebyZ optimization)
    max_retry_rounds: int = 3
    retry_failed_first: bool = True  # Prioritize previously failed stocks
    use_blacklist: bool = True  # Skip blacklisted (delisted) stocks
    auto_update_blacklist: bool = True  # Auto-detect and blacklist delisted stocks


TASK_DISPLAY_NAMES: dict[SyncTask, str] = {
    "mktcap": "市值快照",
    "kline": "日K线",
    "index": "指数数据",
    "weekly": "周K线",
    "financial": "财务数据",
    "sector_list": "板块列表",
    "sector_constituents": "板块成分",
}


@dataclass
class SyncResult:
    """Result of a sync operation."""
    task: SyncTask
    success: bool
    message: str
    rows: int = 0
    source: str = ""
    duration_seconds: float = 0.0


@dataclass(frozen=True)
class SyncProgressUpdate:
    """Progress update emitted during sync execution."""

    event: ProgressEvent
    stage: str | None = None
    task: SyncTask | None = None
    result: SyncResult | None = None


@dataclass
class SyncReport:
    """Report of all sync operations."""
    started_at: str = field(default_factory=utc_now_iso)
    finished_at: str = ""
    results: list[SyncResult] = field(default_factory=list)

    def add(self, result: SyncResult) -> None:
        self.results.append(result)

    def summary(self) -> str:
        total = len(self.results)
        success = sum(1 for r in self.results if r.success)
        failed = total - success
        lines = [
            f"Sync Report: {success}/{total} tasks succeeded, {failed} failed",
            f"Started: {self.started_at}",
            f"Finished: {self.finished_at}",
            "",
        ]
        for r in self.results:
            status = "OK" if r.success else "FAILED"
            lines.append(f"  [{status}] {r.task}: {r.message}")
        return "\n".join(lines)


def _format_failure_samples(
    failures: list[tuple[str, str]],
    *,
    max_samples: int = 3,
) -> str:
    """Format a small set of failed code/reason samples for user-facing summaries."""
    if not failures:
        return ""

    samples = []
    for code, reason in failures[:max_samples]:
        samples.append(f"{code}({reason})")
    suffix = f"; 其余 {len(failures) - max_samples} 只见日志" if len(failures) > max_samples else ""
    return f"; 样例失败: {', '.join(samples)}{suffix}"


def _format_phase_stage(phase_index: int, phase_tasks: list[SyncTask]) -> str:
    """Build a user-friendly phase label."""
    labels = [TASK_DISPLAY_NAMES.get(task, task) for task in phase_tasks]
    joined = "、".join(labels)
    return f"阶段 {phase_index}/3：{joined}"


def _get_quarter_report_dates() -> list[str]:
    """Get standard quarter end dates for the current year and previous year."""
    today = dt.date.today()
    year = today.year
    dates = []
    for y in [year - 1, year]:
        for q in ["0331", "0630", "0930", "1231"]:
            dates.append(f"{y}{q}")
    return sorted(dates, reverse=True)


def _should_update_financial(paths: MarketDataPaths, prov: ProvenanceStore) -> str | None:
    """Check if financial data needs update, return report_date if so."""
    from mytrading.market_data.financial import get_latest_report_date

    latest_available = get_latest_report_date()
    if not latest_available:
        return None

    # Check if we already have this report
    cache_path = paths.financial_report_path(report_date=latest_available)
    if cache_path.exists():
        return None  # Already have latest

    return latest_available


def sync_mktcap(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    """Sync market cap snapshot and update blacklist for delisted stocks."""
    start = time.time()
    try:
        from mytrading.market_data.mktcap import fetch_mktcap_snapshot

        df, used_date, src = fetch_mktcap_snapshot(
            paths=paths,
            prov=prov,
            snapshot_date="today",
            skip_if_recent=not config.force_refresh,
            max_age_days=config.mktcap_max_age_days,
            force_refresh=config.force_refresh,
        )

        # Auto-detect delisted stocks and update blacklist
        blacklist_updated = 0
        if config.auto_update_blacklist and "name" in df.columns:
            delisted = detect_delisted_stocks(df)
            if delisted:
                current_blacklist = load_blacklist(paths)
                new_delisted = set(delisted) - current_blacklist
                if new_delisted:
                    current_blacklist.update(new_delisted)
                    save_blacklist(paths, current_blacklist, "Auto-detected delisted stocks")
                    blacklist_updated = len(new_delisted)
                    print(f"  [blacklist] Added {blacklist_updated} delisted stocks: {', '.join(sorted(new_delisted)[:5])}{'...' if len(new_delisted) > 5 else ''}")

        msg = f"date={used_date}"
        if blacklist_updated > 0:
            msg += f", blacklist+={blacklist_updated}"

        return SyncResult(
            task="mktcap",
            success=True,
            message=msg,
            rows=len(df),
            source=src,
            duration_seconds=time.time() - start,
        )
    except Exception as e:
        return SyncResult(
            task="mktcap",
            success=False,
            message=str(e),
            duration_seconds=time.time() - start,
        )


def sync_kline(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    """Sync daily kline data with blacklist filtering and retry mechanism."""
    start = time.time()
    try:
        from mytrading.market_data.kline_fetch import fetch_kline_batch
        from mytrading.market_data.mktcap import build_universe_from_mktcap, fetch_mktcap_snapshot

        # Get universe from mktcap
        mktcap_df, _, _ = fetch_mktcap_snapshot(
            paths=paths,
            prov=prov,
            snapshot_date="today",
            skip_if_recent=True,
            max_age_days=config.mktcap_max_age_days,
            force_refresh=False,
        )
        codes = build_universe_from_mktcap(
            mktcap=mktcap_df,
            min_mktcap=config.min_mktcap,
            max_mktcap=config.max_mktcap,
            exclude_gem_star_bj=config.exclude_gem_star_bj,
        )

        # Filter out blacklisted stocks
        blacklist_count = 0
        if config.use_blacklist:
            blacklist = load_blacklist(paths)
            if blacklist:
                original_count = len(codes)
                codes = [c for c in codes if c not in blacklist]
                blacklist_count = original_count - len(codes)
                if blacklist_count > 0:
                    print(f"  [kline] Excluded {blacklist_count} blacklisted stocks")

        # Prioritize previously failed stocks
        previous_failed = []
        if config.retry_failed_first:
            previous_failed = load_failed_codes(paths)
            if previous_failed:
                # Put failed codes at the front
                failed_in_pool = [c for c in previous_failed if c in codes]
                other_codes = [c for c in codes if c not in failed_in_pool]
                codes = failed_in_pool + other_codes
                if failed_in_pool:
                    print(f"  [kline] Prioritizing {len(failed_in_pool)} previously failed stocks")

        # Fetch with retry rounds
        all_results = []
        all_failed = []
        codes_to_process = codes

        for round_num in range(1, config.max_retry_rounds + 1):
            if not codes_to_process:
                break

            if round_num > 1:
                print(f"  [kline] Retry round {round_num}: {len(codes_to_process)} stocks")
                time.sleep(2 * round_num)  # Exponential backoff between rounds

            results, failed = fetch_kline_batch(
                codes=codes_to_process,
                start=config.start_date,
                end=config.end_date,
                adjust=config.adjust,
                paths=paths,
                prov=prov,
                workers=config.workers,
                force_update=config.force_refresh,
                incremental=True,
                max_null_ratio=0.3,
                min_rows_threshold=50,
            )

            all_results.extend(results)

            # Prepare for next round
            if failed and round_num < config.max_retry_rounds:
                codes_to_process = failed
            else:
                all_failed = failed
                break

        # Update failed stocks list
        successful_codes = [r.code for r in all_results if r.ok]
        if successful_codes:
            remove_successful_from_failed(paths, successful_codes)
        if all_failed:
            save_failed_codes(paths, all_failed, f"kline sync failed after {config.max_retry_rounds} rounds")

        ok = sum(1 for r in all_results if r.ok)
        updated = sum(1 for r in all_results if r.ok and r.updated)

        failed_details = [
            (result.code, result.reason)
            for result in all_results
            if not result.ok
        ]
        msg = f"total={len(codes)} ok={ok} updated={updated} failed={len(all_failed)}"
        if blacklist_count > 0:
            msg += f" blacklisted={blacklist_count}"
        msg += _format_failure_samples(failed_details)

        return SyncResult(
            task="kline",
            success=len(all_failed) == 0,
            message=msg,
            rows=ok,
            source="mootdx/akshare",
            duration_seconds=time.time() - start,
        )
    except Exception as e:
        return SyncResult(
            task="kline",
            success=False,
            message=str(e),
            duration_seconds=time.time() - start,
        )


def _fetch_one_index(
    code: str,
    start_date: str,
    end_date: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool,
) -> tuple[str, bool]:
    """模块级函数，供 ProcessPoolExecutor 调用（Windows spawn 要求可 pickle）。"""
    try:
        from mytrading.market_data.index_fetch import fetch_index_daily

        fetch_index_daily(
            code=code,
            start=start_date,
            end=end_date,
            paths=paths,
            prov=prov,
            force_refresh=force_refresh,
        )
        return code, True
    except Exception:
        return code, False


def sync_index(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    """Sync index data with parallel fetching."""
    from mytrading.market_data.index_fetch import fetch_index_daily, COMMON_INDICES

    start = time.time()
    ok_count = 0
    failed_indices = []

    # Parallel fetch indices
    indices = list(COMMON_INDICES.keys())
    with ProcessPoolExecutor(max_workers=min(config.workers, len(indices))) as executor:
        futures = {
            executor.submit(
                _fetch_one_index,
                code,
                config.start_date,
                config.end_date,
                paths,
                prov,
                config.force_refresh,
            ): code
            for code in indices
        }
        for future in as_completed(futures):
            code, success = future.result()
            if success:
                ok_count += 1
            else:
                failed_indices.append(code)

    return SyncResult(
        task="index",
        success=len(failed_indices) == 0,
        message=f"{ok_count}/{len(COMMON_INDICES)} indices" + (f", failed: {failed_indices}" if failed_indices else ""),
        rows=ok_count,
        source="mootdx/akshare",
        duration_seconds=time.time() - start,
    )


def sync_weekly(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
    codes: list[str] | None = None,
) -> SyncResult:
    """Sync weekly kline data with blacklist filtering."""
    from mytrading.market_data.weekly import fetch_weekly_batch
    from mytrading.market_data.mktcap import build_universe_from_mktcap, fetch_mktcap_snapshot

    start = time.time()
    try:
        if codes is None:
            # Get universe from mktcap
            mktcap_df, _, _ = fetch_mktcap_snapshot(
                paths=paths,
                prov=prov,
                snapshot_date="today",
                skip_if_recent=True,
                max_age_days=config.mktcap_max_age_days,
                force_refresh=False,
            )
            codes = build_universe_from_mktcap(
                mktcap=mktcap_df,
                min_mktcap=config.min_mktcap,
                max_mktcap=config.max_mktcap,
                exclude_gem_star_bj=config.exclude_gem_star_bj,
            )

        # Filter out blacklisted stocks
        blacklist_count = 0
        if config.use_blacklist:
            blacklist = load_blacklist(paths)
            if blacklist:
                original_count = len(codes)
                codes = [c for c in codes if c not in blacklist]
                blacklist_count = original_count - len(codes)

        results, failed = fetch_weekly_batch(
            codes=codes,
            start=config.start_date,
            end=config.end_date,
            adjust=config.adjust,
            paths=paths,
            prov=prov,
            force_refresh=config.force_refresh,
            use_daily_fallback=True,
        )

        ok = sum(1 for r in results if r.ok)
        failed_details = [
            (result.code, result.reason)
            for result in results
            if not result.ok
        ]
        msg = f"total={len(results)} ok={ok} failed={len(failed)}"
        if blacklist_count > 0:
            msg += f" blacklisted={blacklist_count}"
        msg += _format_failure_samples(failed_details)

        return SyncResult(
            task="weekly",
            success=len(failed) == 0,
            message=msg,
            rows=ok,
            source="mootdx/daily_agg",
            duration_seconds=time.time() - start,
        )
    except Exception as e:
        return SyncResult(
            task="weekly",
            success=False,
            message=str(e),
            duration_seconds=time.time() - start,
        )


def sync_financial(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    """Sync financial report data."""
    import time
    from mytrading.market_data.financial import fetch_financial_report, get_latest_report_date

    start = time.time()
    try:
        report_date = config.financial_report_date
        if not report_date:
            report_date = get_latest_report_date()
            if not report_date:
                return SyncResult(
                    task="financial",
                    success=False,
                    message="Could not determine latest report date",
                    duration_seconds=time.time() - start,
                )

        df, src = fetch_financial_report(
            paths=paths,
            prov=prov,
            report_date=report_date,
            force_refresh=config.force_refresh,
        )

        return SyncResult(
            task="financial",
            success=True,
            message=f"report_date={report_date}",
            rows=len(df),
            source=src,
            duration_seconds=time.time() - start,
        )
    except Exception as e:
        return SyncResult(
            task="financial",
            success=False,
            message=str(e),
            duration_seconds=time.time() - start,
        )


def sync_sector_list(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    """Sync sector (industry and concept) lists."""
    import time
    from mytrading.market_data.sector import fetch_industry_list, fetch_concept_list

    start = time.time()
    try:
        industries, ind_src = fetch_industry_list(
            paths=paths,
            prov=prov,
            force_refresh=config.force_refresh,
        )
        concepts, con_src = fetch_concept_list(
            paths=paths,
            prov=prov,
            force_refresh=config.force_refresh,
        )

        return SyncResult(
            task="sector_list",
            success=True,
            message=f"industries={len(industries)} concepts={len(concepts)}",
            rows=len(industries) + len(concepts),
            source="akshare",
            duration_seconds=time.time() - start,
        )
    except Exception as e:
        return SyncResult(
            task="sector_list",
            success=False,
            message=str(e),
            duration_seconds=time.time() - start,
        )


def run_sync(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
    tasks: list[SyncTask] | None = None,
) -> SyncReport:
    """Run data sync for specified tasks (sequential execution).

    Args:
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        config: SyncConfig instance
        tasks: List of tasks to run. If None, runs all daily tasks.

    Returns:
        SyncReport with results
    """
    report = SyncReport()

    if tasks is None:
        # Default: daily tasks
        tasks = ["mktcap", "kline", "index"]

    for task in tasks:
        if config.dry_run:
            report.add(SyncResult(task=task, success=True, message="[DRY RUN] skipped"))
            continue

        if task == "mktcap":
            report.add(sync_mktcap(paths, prov, config))
        elif task == "kline":
            report.add(sync_kline(paths, prov, config))
        elif task == "index":
            report.add(sync_index(paths, prov, config))
        elif task == "weekly":
            report.add(sync_weekly(paths, prov, config))
        elif task == "financial":
            report.add(sync_financial(paths, prov, config))
        elif task == "sector_list":
            report.add(sync_sector_list(paths, prov, config))
        else:
            report.add(SyncResult(task=task, success=False, message=f"Unknown task: {task}"))

    report.finished_at = utc_now_iso()
    return report


# Task groups for parallel execution
# Group 1: Tasks that must run first (dependencies for others)
PHASE1_TASKS: list[SyncTask] = ["mktcap"]
# Group 2: Tasks that can run in parallel after phase 1
PHASE2_PARALLEL_TASKS: list[SyncTask] = ["kline", "index", "financial", "sector_list"]
# Group 3: Tasks that depend on phase 2 (e.g., weekly depends on daily kline)
PHASE3_TASKS: list[SyncTask] = ["weekly"]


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
        func = _get_task_func(task)
        return func(paths, prov, config)
    except Exception as e:
        return SyncResult(task=task, success=False, message=f"Error: {e}")


def _get_task_func(task: SyncTask) -> Callable[[MarketDataPaths, ProvenanceStore, SyncConfig], SyncResult]:
    """Get the sync function for a task."""
    task_funcs = {
        "mktcap": sync_mktcap,
        "kline": sync_kline,
        "index": sync_index,
        "weekly": sync_weekly,
        "financial": sync_financial,
        "sector_list": sync_sector_list,
    }
    return task_funcs[task]


def run_sync_parallel(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
    tasks: list[SyncTask] | None = None,
    max_workers: int = 4,
    progress_callback: Callable[[SyncProgressUpdate], None] | None = None,
) -> SyncReport:
    """Run data sync with parallel execution for independent tasks.

    Execution phases:
    1. Phase 1: mktcap (required for universe filtering)
    2. Phase 2: kline, index, financial, sector_list (parallel)
    3. Phase 3: weekly (depends on daily kline for fallback)

    Args:
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        config: SyncConfig instance
        tasks: List of tasks to run. If None, runs all tasks.
        max_workers: Maximum parallel workers for phase 2

    Returns:
        SyncReport with results
    """
    report = SyncReport()

    if tasks is None:
        tasks = list(ALL_TASKS)

    # Categorize tasks into phases
    phase1 = [t for t in PHASE1_TASKS if t in tasks]
    phase2 = [t for t in PHASE2_PARALLEL_TASKS if t in tasks]
    phase3 = [t for t in PHASE3_TASKS if t in tasks]

    def emit_progress(update: SyncProgressUpdate) -> None:
        if progress_callback is None:
            return
        progress_callback(update)

    def run_task(task: SyncTask) -> SyncResult:
        emit_progress(SyncProgressUpdate(event="task_started", task=task))
        if config.dry_run:
            result = SyncResult(task=task, success=True, message="[DRY RUN] skipped")
            emit_progress(
                SyncProgressUpdate(event="task_finished", task=task, result=result),
            )
            return result
        try:
            func = _get_task_func(task)
            result = func(paths, prov, config)
        except Exception as e:
            result = SyncResult(task=task, success=False, message=f"Error: {e}")
        emit_progress(
            SyncProgressUpdate(event="task_finished", task=task, result=result),
        )
        return result

    # Phase 1: Sequential (dependencies)
    print(f"[Phase 1] Running prerequisite tasks: {phase1}")
    if phase1:
        emit_progress(
            SyncProgressUpdate(
                event="phase_started",
                stage=_format_phase_stage(1, phase1),
            ),
        )
    for task in phase1:
        result = run_task(task)
        report.add(result)
        print(f"  [{task}] {'OK' if result.success else 'FAILED'}: {result.message}")

    # Phase 2: Parallel execution
    if phase2:
        print(f"[Phase 2] Running parallel tasks: {phase2} (workers={max_workers})")
        emit_progress(
            SyncProgressUpdate(
                event="phase_started",
                stage=_format_phase_stage(2, phase2),
            ),
        )
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            future_to_task = {
                executor.submit(_run_task_in_process, task, paths, prov, config): task
                for task in phase2
            }
            for future in as_completed(future_to_task):
                task = future_to_task[future]
                try:
                    result = future.result()
                except Exception as e:
                    result = SyncResult(task=task, success=False, message=f"Exception: {e}")
                report.add(result)
                print(f"  [{task}] {'OK' if result.success else 'FAILED'}: {result.message}")

    # Phase 3: Sequential (depends on phase 2)
    if phase3:
        print(f"[Phase 3] Running dependent tasks: {phase3}")
        emit_progress(
            SyncProgressUpdate(
                event="phase_started",
                stage=_format_phase_stage(3, phase3),
            ),
        )
        for task in phase3:
            result = run_task(task)
            report.add(result)
            print(f"  [{task}] {'OK' if result.success else 'FAILED'}: {result.message}")

    report.finished_at = utc_now_iso()
    return report


# Predefined task groups
DAILY_TASKS: list[SyncTask] = ["mktcap", "kline", "index"]
WEEKLY_TASKS: list[SyncTask] = ["weekly", "sector_list"]
QUARTERLY_TASKS: list[SyncTask] = ["financial"]
ALL_TASKS: list[SyncTask] = ["mktcap", "kline", "index", "weekly", "financial", "sector_list"]


def main() -> int:
    """One-click data sync entry point with parallel execution."""
    import argparse

    parser = argparse.ArgumentParser(
        prog="scheduler",
        description="Market data sync scheduler with parallel execution.",
    )
    parser.add_argument(
        "--tasks",
        default="all",
        choices=["daily", "weekly", "quarterly", "all"],
        help="Task group to run (default: all)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Max parallel workers for phase 2 tasks (default: 4)",
    )
    parser.add_argument(
        "--start",
        default="2019-01-01",
        help="Start date for kline/index data (default: 2019-01-01)",
    )
    parser.add_argument(
        "--end",
        default="today",
        help="End date for kline/index data (default: today)",
    )
    parser.add_argument(
        "--min-mktcap",
        type=float,
        default=5e9,
        help="Min market cap for stock filtering (default: 5e9)",
    )
    parser.add_argument(
        "--force-refresh",
        action="store_true",
        help="Force refresh all data",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without executing",
    )
    parser.add_argument(
        "--sequential",
        action="store_true",
        help="Use sequential execution instead of parallel",
    )
    parser.add_argument(
        "--data-root",
        default="",
        help="Market data root directory",
    )
    # New optimization options
    parser.add_argument(
        "--max-retry-rounds",
        type=int,
        default=3,
        help="Max retry rounds for failed stocks (default: 3)",
    )
    parser.add_argument(
        "--no-blacklist",
        action="store_true",
        help="Disable blacklist filtering (include delisted stocks)",
    )
    parser.add_argument(
        "--no-retry-failed-first",
        action="store_true",
        help="Don't prioritize previously failed stocks",
    )
    parser.add_argument(
        "--retry-failed-only",
        action="store_true",
        help="Only retry previously failed stocks (skip others)",
    )

    args = parser.parse_args()

    # Setup paths
    from mytrading.market_data.paths import MarketDataPaths, default_data_root

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    # Determine tasks
    task_map = {
        "daily": DAILY_TASKS,
        "weekly": WEEKLY_TASKS,
        "quarterly": QUARTERLY_TASKS,
        "all": ALL_TASKS,
    }
    tasks = list(task_map[args.tasks])

    # Build config with optimization options
    config = SyncConfig(
        start_date=args.start,
        end_date=args.end,
        min_mktcap=args.min_mktcap,
        force_refresh=args.force_refresh,
        dry_run=args.dry_run,
        max_retry_rounds=args.max_retry_rounds,
        use_blacklist=not args.no_blacklist,
        retry_failed_first=not args.no_retry_failed_first,
        auto_update_blacklist=not args.no_blacklist,
    )

    # Show current status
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

    # Run sync
    if args.sequential:
        report = run_sync(paths, prov, config, tasks)
    else:
        report = run_sync_parallel(paths, prov, config, tasks, max_workers=args.workers)

    print()
    print("=" * 60)
    print(report.summary())

    # Show final status
    final_failed = load_failed_codes(paths)
    if final_failed:
        print(f"\nRemaining failed stocks: {len(final_failed)}")
        print(f"  (saved to {paths.data_root / 'failed_stocks.txt'})")

    print("=" * 60)

    failed_count = sum(1 for r in report.results if not r.success)
    return 1 if failed_count > 0 else 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
