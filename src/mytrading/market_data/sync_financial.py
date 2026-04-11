# ABOUTME: 财务报告数据同步任务，自动检测最新报告期。
"""Sync financial report data."""
from __future__ import annotations

import time

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_config import SyncConfig, SyncResult


def sync_financial(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    """Sync financial report data."""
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
