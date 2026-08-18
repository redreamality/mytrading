# ABOUTME: 日K线同步任务，含黑名单过滤、失败重试和增量更新。
"""Sync daily kline data with blacklist filtering and retry mechanism."""
from __future__ import annotations

import time

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_blacklist import load_blacklist
from mytrading.market_data.scheduler_config import SyncConfig, SyncResult, _format_failure_samples
from mytrading.market_data.scheduler_failures import (
    load_failed_codes,
    remove_successful_from_failed,
    save_failed_codes,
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
                if blacklist_count > 0:
                    print(f"  [kline] Excluded {blacklist_count} blacklisted stocks")

        if config.retry_failed_first:
            previous_failed = load_failed_codes(paths)
            if previous_failed:
                failed_in_pool = [c for c in previous_failed if c in codes]
                other_codes = [c for c in codes if c not in failed_in_pool]
                codes = failed_in_pool + other_codes
                if failed_in_pool:
                    print(f"  [kline] Prioritizing {len(failed_in_pool)} previously failed stocks")

        all_results = []
        all_failed = []
        codes_to_process = codes

        for round_num in range(1, config.max_retry_rounds + 1):
            if not codes_to_process:
                break
            if round_num > 1:
                print(f"  [kline] Retry round {round_num}: {len(codes_to_process)} stocks")
                time.sleep(2 * round_num)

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
                verify_consistency=False,
            )
            all_results.extend(results)

            if failed and round_num < config.max_retry_rounds:
                codes_to_process = failed
            else:
                all_failed = failed
                break

        successful_codes = [r.code for r in all_results if r.ok]
        if successful_codes:
            remove_successful_from_failed(paths, successful_codes)
        if all_failed:
            save_failed_codes(
                paths, all_failed,
                f"kline sync failed after {config.max_retry_rounds} rounds",
            )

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
