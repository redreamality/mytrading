from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class DoubleThirtySnapshot:
    passed: bool
    wave_gain_pct: float
    bull_turnover_pct: float
    bull_bar_count: int
    gap_count: int
    max_volume_in_lower_half: bool


def build_double_thirty_snapshot(
    hist: pd.DataFrame,
    *,
    lookback: int = 40,
    min_bull_pct: float = 0.03,
    max_wave_gain_pct: float = 0.40,
    max_bull_turnover_pct: float = 40.0,
    max_gap_pct: float = 0.03,
) -> DoubleThirtySnapshot:
    required = {"date", "open", "high", "low", "close", "volume", "turnover_rate"}
    if hist.empty or len(hist) < lookback + 2 or not required.issubset(hist.columns):
        return _empty()

    ordered = hist.sort_values("date").reset_index(drop=True)
    window = ordered.iloc[-lookback:].copy()
    prev_close = window["close"].astype(float).shift(1)
    pct = window["close"].astype(float) / prev_close - 1.0
    gap = window["open"].astype(float) / prev_close - 1.0
    bull_mask = (
        (window["close"].astype(float) > window["open"].astype(float))
        & (pct >= min_bull_pct)
    )
    bulls = window[bull_mask].copy()
    if bulls.empty:
        return _empty()

    start, end = int(bulls.index.min()), int(bulls.index.max())
    wave = window.loc[start:end]
    base_low = float(wave["low"].min())
    wave_high = float(wave["high"].max())
    wave_gain = wave_high / base_low - 1.0 if base_low > 0 else np.inf
    turnover = float(pd.to_numeric(bulls["turnover_rate"], errors="coerce").sum())
    gap_count = int((gap.loc[bulls.index] > max_gap_pct).sum())
    max_volume_idx = int(wave["volume"].astype(float).idxmax())
    lower_half = max_volume_idx <= start + (end - start) / 2
    passed = (
        np.isfinite(wave_gain)
        and wave_gain <= max_wave_gain_pct
        and turnover <= max_bull_turnover_pct
        and gap_count == 0
        and bool(lower_half)
    )
    return DoubleThirtySnapshot(
        bool(passed), float(wave_gain), turnover, int(len(bulls)), gap_count, bool(lower_half),
    )


def _empty() -> DoubleThirtySnapshot:
    return DoubleThirtySnapshot(False, np.nan, np.nan, 0, 0, False)
