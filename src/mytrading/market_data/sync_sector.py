# ABOUTME: 板块列表同步任务，抓取行业和概念板块。
"""Sync sector (industry and concept) lists."""
from __future__ import annotations

import time

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_config import SyncConfig, SyncResult


def sync_sector_list(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    """Sync sector (industry and concept) lists."""
    from mytrading.market_data.sector import fetch_concept_list, fetch_industry_list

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
