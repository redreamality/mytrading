"""Batch fetching for weekly kline data."""
from __future__ import annotations

from dataclasses import dataclass

from mytrading.market_data.paths import normalize_cn_equity_code
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.weekly import WeeklySource, fetch_weekly_kline


@dataclass(frozen=True)
class FetchWeeklyResult:
    """Result of fetching weekly kline for one stock."""
    code: str
    ok: bool
    source: WeeklySource | None
    reason: str


def fetch_weekly_batch(
    *,
    codes: list[str],
    start: str,
    end: str,
    adjust: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
    use_daily_fallback: bool = True,
) -> tuple[list[FetchWeeklyResult], list[str]]:
    """Fetch weekly kline for multiple stocks.

    Args:
        codes: List of stock codes
        start: Start date
        end: End date
        adjust: Adjustment type
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache
        use_daily_fallback: If True, aggregate from daily if mootdx fails

    Returns:
        Tuple of (list of results, list of failed codes)
    """
    codes = [normalize_cn_equity_code(c) for c in codes]
    results: list[FetchWeeklyResult] = []
    failed: list[str] = []

    for code in codes:
        try:
            df, src = fetch_weekly_kline(
                code=code,
                start=start,
                end=end,
                adjust=adjust,
                paths=paths,
                prov=prov,
                force_refresh=force_refresh,
                use_daily_fallback=use_daily_fallback,
            )
            results.append(FetchWeeklyResult(code=code, ok=True, source=src, reason="ok"))
        except Exception as e:
            results.append(FetchWeeklyResult(code=code, ok=False, source=None, reason=str(e)))
            failed.append(code)

    return results, failed
