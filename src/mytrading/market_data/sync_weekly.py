# ABOUTME: 周K线同步任务，含黑名单过滤，依赖日K线数据做回退。
"""Sync weekly kline data with blacklist filtering."""
from __future__ import annotations

import time

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_blacklist import load_blacklist
from mytrading.market_data.scheduler_config import SyncConfig, SyncResult, _format_failure_samples


def sync_weekly(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
    codes: list[str] | None = None,
) -> SyncResult:
    """Sync weekly kline data with blacklist filtering."""
    from mytrading.market_data.mktcap import build_universe_from_mktcap, fetch_mktcap_snapshot
    from mytrading.market_data.weekly_batch import fetch_weekly_batch

    start = time.time()
    try:
        if codes is None:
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
