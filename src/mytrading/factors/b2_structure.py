from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators.zx_lines import compute_zx_lines


@dataclass(frozen=True)
class B2DisasterRebuildSnapshot:
    passed: bool
    prior_bull_offset: int
    prior_bull_pct_change: float
    pullback_yellow_distance_pct: float
    pullback_volume_ratio: float


@dataclass(frozen=True)
class B2EagerMoveSnapshot:
    passed: bool
    prior_range_pct: float
    red_green_volume_ratio: float
    breakout_margin_pct: float
    prior_attempts: int


def build_b2_disaster_rebuild_snapshot(
    hist: pd.DataFrame,
    *,
    min_gap: int = 4,
    max_gap: int = 30,
    min_bull_pct: float = 0.04,
    min_bull_volume_ratio: float = 1.2,
    max_pullback_yellow_distance_pct: float = 0.03,
    max_pullback_volume_ratio: float = 0.85,
) -> B2DisasterRebuildSnapshot:
    if hist.empty or len(hist) < max_gap + 3:
        return _empty_disaster()
    ordered = hist.sort_values("date").reset_index(drop=True)
    today_idx = len(ordered) - 1
    first_idx = _find_prior_bull(ordered, today_idx, min_gap, max_gap, min_bull_pct, min_bull_volume_ratio)
    if first_idx is None:
        return _empty_disaster()

    white, yellow = compute_zx_lines(ordered)
    middle = ordered.iloc[first_idx + 1:today_idx]
    yellow_mid = yellow.iloc[first_idx + 1:today_idx].astype(float)
    if middle.empty or yellow_mid.dropna().empty:
        return _empty_disaster()
    distances = (middle["low"].astype(float).to_numpy() / yellow_mid.to_numpy(dtype=float)) - 1.0
    yellow_distance = float(np.nanmin(np.abs(distances)))
    prior_volume = float(ordered.iloc[first_idx]["volume"])
    pullback_volume_ratio = float(middle["volume"].astype(float).mean() / prior_volume) if prior_volume > 0 else np.inf
    pct, _ = _bull_stats(ordered, first_idx)
    passed = (
        np.isfinite(yellow_distance)
        and yellow_distance <= max_pullback_yellow_distance_pct
        and pullback_volume_ratio <= max_pullback_volume_ratio
        and np.isfinite(float(white.iloc[-1]))
    )
    return B2DisasterRebuildSnapshot(
        bool(passed), first_idx - today_idx, pct, yellow_distance, pullback_volume_ratio,
    )


def build_b2_eager_move_snapshot(
    hist: pd.DataFrame,
    *,
    lookback: int = 30,
    max_prior_range_pct: float = 0.22,
    min_red_green_volume_ratio: float = 1.15,
    min_breakout_margin_pct: float = -0.08,
    min_prior_attempts: int = 0,
) -> B2EagerMoveSnapshot:
    if hist.empty or len(hist) < lookback + 2:
        return _empty_eager()
    ordered = hist.sort_values("date").reset_index(drop=True)
    prior = ordered.iloc[-(lookback + 1):-1]
    prior_high = float(prior["high"].max())
    prior_low = float(prior["low"].min())
    prior_range = prior_high / prior_low - 1.0 if prior_low > 0 else np.inf
    red_volume = float(prior.loc[prior["close"] >= prior["open"], "volume"].sum())
    green_volume = float(prior.loc[prior["close"] < prior["open"], "volume"].sum())
    red_green_ratio = red_volume / green_volume if green_volume > 0 else np.inf
    close_price = float(ordered.iloc[-1]["close"])
    breakout_margin = close_price / prior_high - 1.0 if prior_high > 0 else np.nan
    attempts = _count_prior_attempts(prior)
    passed = (
        prior_range <= max_prior_range_pct
        and red_green_ratio >= min_red_green_volume_ratio
        and breakout_margin >= min_breakout_margin_pct
        and attempts >= min_prior_attempts
    )
    return B2EagerMoveSnapshot(
        bool(passed), prior_range, red_green_ratio, breakout_margin, attempts,
    )


def _find_prior_bull(
    ordered: pd.DataFrame, today_idx: int, min_gap: int, max_gap: int,
    min_bull_pct: float, min_volume_ratio: float,
) -> int | None:
    for idx in range(today_idx - min_gap, max(0, today_idx - max_gap) - 1, -1):
        pct, volume_ratio = _bull_stats(ordered, idx)
        if (
            float(ordered.iloc[idx]["close"]) > float(ordered.iloc[idx]["open"])
            and pct >= min_bull_pct
            and volume_ratio >= min_volume_ratio
        ):
            return idx
    return None


def _bull_stats(ordered: pd.DataFrame, idx: int) -> tuple[float, float]:
    prev_close = float(ordered.iloc[idx - 1]["close"]) if idx > 0 else 0.0
    close_price = float(ordered.iloc[idx]["close"])
    pct = close_price / prev_close - 1.0 if prev_close > 0 else np.nan
    avg_volume = float(ordered.iloc[max(0, idx - 5):idx]["volume"].mean())
    volume_ratio = float(ordered.iloc[idx]["volume"]) / avg_volume if avg_volume > 0 else np.nan
    return pct, volume_ratio


def _count_prior_attempts(prior: pd.DataFrame) -> int:
    prev_close = prior["close"].shift(1).astype(float)
    pct = prior["close"].astype(float) / prev_close - 1.0
    avg_volume = prior["volume"].astype(float).shift(1).rolling(5, min_periods=2).mean()
    volume_ratio = prior["volume"].astype(float) / avg_volume
    attempts = (
        (prior["close"].astype(float) >= prior["open"].astype(float))
        & (pct >= 0.03)
        & (volume_ratio >= 1.1)
    )
    return int(attempts.sum())


def _empty_disaster() -> B2DisasterRebuildSnapshot:
    return B2DisasterRebuildSnapshot(False, 0, np.nan, np.nan, np.nan)


def _empty_eager() -> B2EagerMoveSnapshot:
    return B2EagerMoveSnapshot(False, np.nan, np.nan, np.nan, 0)
