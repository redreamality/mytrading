from __future__ import annotations

from datetime import date

from mytrading.market_data.active_market_regime import build_active_market_regime_states
from mytrading.market_data.active_market_value import load_active_market_value_daily
from mytrading.market_data.paths import MarketDataPaths


def allowed_regime_days(
    paths: MarketDataPaths,
    trading_days: list[date],
    *,
    block_regimes: list[str],
    bull_start_threshold: float,
    bear_start_threshold: float,
) -> set[date]:
    if not block_regimes:
        return set(trading_days)
    frame = load_active_market_value_daily(paths)
    regimes = _regime_by_day(
        frame,
        bull_start_threshold=bull_start_threshold,
        bear_start_threshold=bear_start_threshold,
    )
    allowed: set[date] = set()
    latest_regime = "unknown"
    for day in sorted(trading_days):
        latest_regime = regimes.get(day, latest_regime)
        if latest_regime not in block_regimes:
            allowed.add(day)
    return allowed


def _regime_by_day(
    frame,
    *,
    bull_start_threshold: float,
    bear_start_threshold: float,
) -> dict[date, str]:
    states = build_active_market_regime_states(
        frame,
        bull_start_threshold=bull_start_threshold,
        bear_start_threshold=bear_start_threshold,
    )
    return {date.fromisoformat(state.date): state.regime for state in states}
