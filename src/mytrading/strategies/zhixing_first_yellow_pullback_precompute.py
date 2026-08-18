from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.factors import scan_first_yellow_pullback_positions
from mytrading.strategies.base_methods import is_tradable_bar


def precompute_first_yellow_pullback_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    lookback_days: int,
    min_white_above_days: int,
    max_reclaim_days: int | None,
    max_touch_breach_pct: float | None,
    yellow_slope_days: int,
    min_yellow_slope_pct: float,
) -> dict[str, list[date]]:
    day_set = set(trading_days)
    if not day_set:
        return {}
    signals: dict[str, list[date]] = {}
    for code, frame in data.items():
        if frame.empty:
            continue
        ordered = frame.sort_values("date").reset_index(drop=True)
        positions = scan_first_yellow_pullback_positions(
            ordered,
            lookback_days=lookback_days,
            min_white_above_days=min_white_above_days,
            max_reclaim_days=max_reclaim_days,
            max_touch_breach_pct=max_touch_breach_pct,
            yellow_slope_days=yellow_slope_days,
            min_yellow_slope_pct=min_yellow_slope_pct,
        )
        dates = pd.to_datetime(ordered["date"]).dt.date
        matched = [
            dates.iloc[pos]
            for pos in positions
            if dates.iloc[pos] in day_set and is_tradable_bar(ordered.iloc[pos])
        ]
        if matched:
            signals[code] = matched
    return signals
