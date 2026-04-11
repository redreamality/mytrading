# ABOUTME: 指数数据同步任务，支持多进程并行抓取。
"""Sync index data with parallel fetching."""
from __future__ import annotations

import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_config import SyncConfig, SyncResult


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
    from mytrading.market_data.index_batch import COMMON_INDICES

    start = time.time()
    ok_count = 0
    failed_indices = []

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
        message=(
            f"{ok_count}/{len(COMMON_INDICES)} indices"
            + (f", failed: {failed_indices}" if failed_indices else "")
        ),
        rows=ok_count,
        source="mootdx/akshare",
        duration_seconds=time.time() - start,
    )
