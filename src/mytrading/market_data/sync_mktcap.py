# ABOUTME: 市值快照同步任务，含退市股票自动检测和黑名单更新。
"""Sync market cap snapshot and update blacklist for delisted stocks."""
from __future__ import annotations

import time

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_blacklist import (
    detect_delisted_stocks,
    load_blacklist,
    save_blacklist,
)
from mytrading.market_data.scheduler_config import SyncConfig, SyncResult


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
                    print(
                        f"  [blacklist] Added {blacklist_updated} delisted stocks: "
                        f"{', '.join(sorted(new_delisted)[:5])}"
                        f"{'...' if len(new_delisted) > 5 else ''}"
                    )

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
