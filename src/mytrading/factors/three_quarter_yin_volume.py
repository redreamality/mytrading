from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ThreeQuarterYinVolumeSnapshot:
    triggered: bool
    decline_pct: float
    volume_to_breakout_ratio: float
    prior_pct_change: float
    prior_breakout_margin_pct: float


def build_three_quarter_yin_volume_snapshot(
    hist: pd.DataFrame,
    *,
    lookback: int = 20,
    prior_min_pct_change: float = 0.04,
    prior_min_volume_ratio: float = 1.2,
    volume_ratio_floor: float = 0.65,
    volume_ratio_ceiling: float = 0.85,
    near_zero_tolerance: float = 0.002,
) -> ThreeQuarterYinVolumeSnapshot:
    if hist.empty or len(hist) < lookback + 3:
        return _empty_snapshot()

    ordered = hist.sort_values("date").reset_index(drop=True)
    today = ordered.iloc[-1]
    prior = ordered.iloc[-2]
    before = ordered.iloc[-(lookback + 2):-2]

    prior_pct = _pct(float(prior["close"]), float(ordered.iloc[-3]["close"]))
    prior_high = float(before["high"].max())
    prior_breakout_margin = (
        float(prior["close"]) / prior_high - 1.0 if prior_high > 0 else float("nan")
    )
    avg_volume = float(before["volume"].astype(float).mean())
    prior_volume_ratio = float(prior["volume"]) / avg_volume if avg_volume > 0 else float("nan")
    decline_pct = _pct(float(today["close"]), float(prior["close"]))
    volume_to_prior = (
        float(today["volume"]) / float(prior["volume"])
        if float(prior["volume"]) > 0
        else float("nan")
    )

    prior_breakout = (
        np.isfinite(prior_pct)
        and prior_pct >= prior_min_pct_change
        and np.isfinite(prior_volume_ratio)
        and prior_volume_ratio >= prior_min_volume_ratio
        and np.isfinite(prior_breakout_margin)
        and prior_breakout_margin >= 0.0
    )
    triggered = (
        prior_breakout
        and decline_pct <= -near_zero_tolerance
        and np.isfinite(volume_to_prior)
        and volume_ratio_floor <= volume_to_prior <= volume_ratio_ceiling
    )
    return ThreeQuarterYinVolumeSnapshot(
        triggered=bool(triggered),
        decline_pct=decline_pct,
        volume_to_breakout_ratio=volume_to_prior,
        prior_pct_change=prior_pct,
        prior_breakout_margin_pct=prior_breakout_margin,
    )


def _pct(value: float, base: float) -> float:
    return value / base - 1.0 if base > 0 else float("nan")


def _empty_snapshot() -> ThreeQuarterYinVolumeSnapshot:
    return ThreeQuarterYinVolumeSnapshot(
        triggered=False,
        decline_pct=float("nan"),
        volume_to_breakout_ratio=float("nan"),
        prior_pct_change=float("nan"),
        prior_breakout_margin_pct=float("nan"),
    )
