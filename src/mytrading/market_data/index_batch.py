"""Batch fetching for common market indices."""
from __future__ import annotations

import pandas as pd

from mytrading.market_data.index_fetch import IndexSource, fetch_index_daily
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore


COMMON_INDICES = {
    "sh000001": "上证指数",
    "sh000016": "上证50",
    "sh000300": "沪深300",
    "sh000905": "中证500",
    "sz399001": "深证成指",
    "sz399006": "创业板指",
    "sz399673": "创业板50",
}


def fetch_common_indices(
    *,
    start: str,
    end: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
    codes: list[str] | None = None,
) -> dict[str, tuple[pd.DataFrame, IndexSource]]:
    """Fetch multiple common indices.

    Args:
        start: Start date
        end: End date
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache
        codes: Optional list of specific codes to fetch.
               If None, fetches all COMMON_INDICES.

    Returns:
        Dict mapping code to (DataFrame, source) tuple
    """
    if codes is None:
        codes = list(COMMON_INDICES.keys())

    results = {}
    for code in codes:
        try:
            df, src = fetch_index_daily(
                code=code,
                start=start,
                end=end,
                paths=paths,
                prov=prov,
                force_refresh=force_refresh,
            )
            results[code] = (df, src)
        except Exception as e:
            print(f"Warning: Failed to fetch {code}: {e}")

    return results
