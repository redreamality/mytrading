from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class KeyKBreakoutParams:
    lookback: int = 20
    min_pct_change: float = 0.04
    min_volume_ratio: float = 1.5
    max_upper_wick_pct: float = 0.03
    min_breakout_margin_pct: float = 0.0
    max_prior_range_pct: float = 0.35


@dataclass(frozen=True)
class KeyKBreakoutSnapshot:
    passed: bool
    pct_change: float
    volume_ratio: float
    upper_wick_pct: float
    prior_high: float
    prior_low: float
    breakout_margin_pct: float
    management_high: float
    management_low: float
    management_mid: float


def build_key_k_breakout_snapshot(
    hist: pd.DataFrame,
    *,
    params: KeyKBreakoutParams | None = None,
) -> KeyKBreakoutSnapshot:
    params = params or KeyKBreakoutParams()
    if hist.empty or len(hist) < params.lookback + 2:
        return _empty_snapshot()

    ordered = hist.sort_values("date").reset_index(drop=True)
    today = ordered.iloc[-1]
    prev = ordered.iloc[-2]
    prev_window = ordered.iloc[-(params.lookback + 1):-1]

    open_price = float(today["open"])
    high_price = float(today["high"])
    low_price = float(today["low"])
    close_price = float(today["close"])
    prev_close = float(prev["close"])
    pct_change = close_price / prev_close - 1.0 if prev_close > 0 else float("nan")
    if close_price <= open_price or not np.isfinite(pct_change):
        return _empty_snapshot(pct_change=pct_change)

    body_top = max(open_price, close_price)
    upper_wick_pct = (high_price - body_top) / body_top if body_top > 0 else float("inf")
    avg_volume = float(prev_window["volume"].astype(float).mean())
    volume_ratio = float(today["volume"]) / avg_volume if avg_volume > 0 else float("nan")
    prior_high = float(prev_window["high"].max())
    prior_low = float(prev_window["low"].min())
    breakout_margin = close_price / prior_high - 1.0 if prior_high > 0 else float("nan")
    prior_range_pct = prior_high / prior_low - 1.0 if prior_low > 0 else float("inf")

    passed = (
        pct_change >= params.min_pct_change
        and np.isfinite(volume_ratio)
        and volume_ratio >= params.min_volume_ratio
        and upper_wick_pct <= params.max_upper_wick_pct
        and np.isfinite(breakout_margin)
        and breakout_margin >= params.min_breakout_margin_pct
        and prior_range_pct <= params.max_prior_range_pct
    )
    return KeyKBreakoutSnapshot(
        passed=passed,
        pct_change=pct_change,
        volume_ratio=volume_ratio,
        upper_wick_pct=upper_wick_pct,
        prior_high=prior_high,
        prior_low=prior_low,
        breakout_margin_pct=breakout_margin,
        management_high=high_price,
        management_low=low_price,
        management_mid=(high_price + low_price) / 2.0,
    )


def _empty_snapshot(pct_change: float = float("nan")) -> KeyKBreakoutSnapshot:
    return KeyKBreakoutSnapshot(
        passed=False,
        pct_change=pct_change,
        volume_ratio=float("nan"),
        upper_wick_pct=float("nan"),
        prior_high=float("nan"),
        prior_low=float("nan"),
        breakout_margin_pct=float("nan"),
        management_high=float("nan"),
        management_low=float("nan"),
        management_mid=float("nan"),
    )
