# ABOUTME: 数据同步配置和结果数据类，包含 SyncConfig, SyncResult, SyncReport 等。
"""Sync configuration, result types, and formatting helpers."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Literal

from mytrading.market_data.provenance import utc_now_iso

SyncTask = Literal[
    "mktcap", "kline", "index", "active_market_value", "weekly",
    "financial", "sector_list", "sector_constituents",
]
ProgressEvent = Literal["phase_started", "task_started", "task_finished"]

TASK_DISPLAY_NAMES: dict[SyncTask, str] = {
    "mktcap": "市值快照",
    "kline": "日K线",
    "index": "指数数据",
    "active_market_value": "活跃市值",
    "weekly": "周K线",
    "financial": "财务数据",
    "sector_list": "板块列表",
    "sector_constituents": "板块成分",
}


@dataclass
class SyncConfig:
    """Configuration for data sync."""

    start_date: str = "2019-01-01"
    end_date: str = "today"
    adjust: str = "qfq"
    workers: int = 3
    min_mktcap: float = 5e9
    max_mktcap: float = float("+inf")
    exclude_gem_star_bj: bool = False
    mktcap_max_age_days: int = 7
    financial_report_date: str = ""
    fetch_sector_constituents: bool = False
    force_refresh: bool = False
    dry_run: bool = False
    max_retry_rounds: int = 3
    retry_failed_first: bool = True
    use_blacklist: bool = True
    auto_update_blacklist: bool = True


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
    suffix = (
        f"; 其余 {len(failures) - max_samples} 只见日志"
        if len(failures) > max_samples
        else ""
    )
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


def _should_update_financial(paths, prov) -> str | None:
    """Check if financial data needs update, return report_date if so."""
    from mytrading.market_data.financial import get_latest_report_date

    latest_available = get_latest_report_date()
    if not latest_available:
        return None
    cache_path = paths.financial_report_path(report_date=latest_available)
    if cache_path.exists():
        return None
    return latest_available
