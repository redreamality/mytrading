from __future__ import annotations

import time

from mytrading.market_data.active_market_regime import (
    format_active_market_regime_summary,
    load_active_market_regime_state,
)
from mytrading.market_data.active_market_value import fetch_active_market_value_daily
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_config import SyncConfig, SyncResult


def sync_active_market_value(
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    config: SyncConfig,
) -> SyncResult:
    start = time.time()
    try:
        df, source = fetch_active_market_value_daily(
            paths=paths,
            prov=prov,
            full_history=bool(config.force_refresh),
        )
        latest = str(df["date"].max()) if not df.empty else "none"
        state = load_active_market_regime_state(paths)
        regime = "" if state is None else f"; {format_active_market_regime_summary(state)}"
        return SyncResult(
            task="active_market_value",
            success=True,
            message=f"rows={len(df)} latest={latest}{regime}",
            rows=int(len(df)),
            source=source,
            duration_seconds=time.time() - start,
        )
    except Exception as exc:
        return SyncResult(
            task="active_market_value",
            success=False,
            message=f"Error: {exc}",
            source="0amv-private-tcp",
            duration_seconds=time.time() - start,
        )
