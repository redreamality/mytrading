from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ViolentKlineSnapshot:
    passed: bool
    pct_change: float
    volume_ratio: float
    bottom_position: float
    score: float


@dataclass(frozen=True)
class BottomViolentRetestSnapshot:
    passed: bool
    score: float
    anchor_offset: int
    anchor_pct_change: float
    anchor_volume_ratio: float
    shrink_ratio: float
    low_hold_ratio: float


def score_violent_kline_retest_signal(hist: pd.DataFrame) -> float:
    if hist is None or len(hist) < 30:
        return 0.0
    ordered = hist.sort_values("date").tail(140)
    arrays = _arrays_from_frame(ordered)
    return _current_strength(arrays) + build_bottom_violent_retest_snapshot(ordered).score


def build_violent_kline_snapshot(
    hist: pd.DataFrame,
    *,
    pos: int | None = None,
    min_pct_change: float = 0.05,
    min_volume_ratio: float = 2.0,
    volume_lookback: int = 20,
    bottom_lookback: int = 120,
    max_bottom_position: float = 0.70,
) -> ViolentKlineSnapshot:
    if hist is None or hist.empty:
        return ViolentKlineSnapshot(False, float("nan"), float("nan"), float("nan"), 0.0)
    ordered = hist.sort_values("date")
    if pos is None:
        pos = len(ordered) - 1
    if pos < 1 or pos >= len(ordered):
        return ViolentKlineSnapshot(False, float("nan"), float("nan"), float("nan"), 0.0)
    arrays = _arrays_from_frame(ordered)
    return _violent_kline_at(
        pos,
        arrays,
        min_pct_change=min_pct_change,
        min_volume_ratio=min_volume_ratio,
        volume_lookback=volume_lookback,
        bottom_lookback=bottom_lookback,
        max_bottom_position=max_bottom_position,
    )


def build_bottom_violent_retest_snapshot(
    hist: pd.DataFrame,
    *,
    gap_min: int = 3,
    gap_max: int = 30,
    shrink_max_ratio: float = 0.90,
    low_buffer: float = 0.98,
) -> BottomViolentRetestSnapshot:
    if hist is None or len(hist) < gap_min + 2:
        return BottomViolentRetestSnapshot(False, 0.0, 0, float("nan"), float("nan"), float("nan"), float("nan"))
    ordered = hist.sort_values("date").tail(140)
    arrays = _arrays_from_frame(ordered)
    open_vals, high_vals, low_vals, close_vals, volume_vals = arrays
    today_idx = len(close_vals) - 1
    best = BottomViolentRetestSnapshot(False, 0.0, 0, float("nan"), float("nan"), float("nan"), float("nan"))
    for anchor_idx in range(today_idx - gap_min, max(0, today_idx - gap_max) - 1, -1):
        anchor = _violent_kline_at(anchor_idx, arrays)
        if not anchor.passed:
            continue
        middle_vol = volume_vals[anchor_idx + 1:today_idx]
        if len(middle_vol) == 0:
            continue
        shrink = float(np.nanmax(middle_vol) / volume_vals[anchor_idx])
        low_hold = float(np.nanmin(low_vals[anchor_idx + 1:today_idx]) / low_vals[anchor_idx])
        if shrink > shrink_max_ratio or low_hold < low_buffer:
            continue
        if not _without_distribution(anchor_idx, today_idx, close_vals, volume_vals):
            continue
        quality = 50.0 + anchor.score
        quality += max(0.0, 1.0 - shrink) * 20.0
        quality += max(0.0, low_hold - 1.0) * 20.0
        if quality > best.score:
            best = BottomViolentRetestSnapshot(
                passed=True,
                score=quality,
                anchor_offset=anchor_idx - today_idx,
                anchor_pct_change=anchor.pct_change,
                anchor_volume_ratio=anchor.volume_ratio,
                shrink_ratio=shrink,
                low_hold_ratio=low_hold,
            )
    return best


def _arrays_from_frame(df: pd.DataFrame) -> tuple[np.ndarray, ...]:
    return (
        df["open"].to_numpy(dtype=float),
        df["high"].to_numpy(dtype=float),
        df["low"].to_numpy(dtype=float),
        df["close"].to_numpy(dtype=float),
        df["volume"].to_numpy(dtype=float),
    )


def _violent_kline_at(
    idx: int, arrays: tuple[np.ndarray, ...], *, min_pct_change: float = 0.05,
    min_volume_ratio: float = 2.0, volume_lookback: int = 20,
    bottom_lookback: int = 120, max_bottom_position: float = 0.70,
) -> ViolentKlineSnapshot:
    open_vals, high_vals, _, close_vals, volume_vals = arrays
    pct, volume_ratio = _bar_stats(idx, close_vals, volume_vals, volume_lookback)
    bottom_position = _bottom_position(idx, close_vals, bottom_lookback)
    score = pct * 200.0 + min(volume_ratio, 5.0) * 4.0
    passed = (
        close_vals[idx] > open_vals[idx]
        and np.isfinite(pct)
        and pct >= min_pct_change
        and np.isfinite(volume_ratio)
        and volume_ratio >= min_volume_ratio
        and np.isfinite(bottom_position)
        and bottom_position <= max_bottom_position
        and high_vals[idx] >= max(open_vals[idx], close_vals[idx])
    )
    return ViolentKlineSnapshot(passed, pct, volume_ratio, bottom_position, score)


def _current_strength(arrays: tuple[np.ndarray, ...]) -> float:
    open_vals, high_vals, _, close_vals, volume_vals = arrays
    idx = len(close_vals) - 1
    pct, volume_ratio = _bar_stats(idx, close_vals, volume_vals, 20)
    pct = pct if np.isfinite(pct) else 0.0
    volume_ratio = volume_ratio if np.isfinite(volume_ratio) else 0.0
    body_top = max(open_vals[idx], close_vals[idx])
    upper_wick = (high_vals[idx] - body_top) / body_top if body_top > 0 else 1.0
    return pct * 100.0 + min(volume_ratio, 5.0) * 2.0 - upper_wick * 20.0


def _bottom_position(idx: int, close_vals: np.ndarray, bottom_lookback: int) -> float:
    window = close_vals[max(0, idx - bottom_lookback):idx + 1]
    if len(window) < 40:
        return float("nan")
    low = float(np.nanmin(window))
    high = float(np.nanmax(window))
    if not np.isfinite(low) or not np.isfinite(high):
        return float("nan")
    if high <= low:
        return 0.0
    return float((close_vals[idx] - low) / (high - low))


def _without_distribution(
    anchor_idx: int, today_idx: int,
    close_vals: np.ndarray, volume_vals: np.ndarray,
) -> bool:
    anchor_volume = volume_vals[anchor_idx]
    for idx in range(anchor_idx + 1, today_idx):
        pct, _ = _bar_stats(idx, close_vals, volume_vals, 20)
        if volume_vals[idx] >= anchor_volume * 1.2 and np.isfinite(pct) and pct <= -0.03:
            return False
    return True


def _bar_stats(
    idx: int, close_vals: np.ndarray,
    volume_vals: np.ndarray, volume_lookback: int,
) -> tuple[float, float]:
    if idx < 1:
        return float("nan"), float("nan")
    prev_close = close_vals[idx - 1]
    pct_change = close_vals[idx] / prev_close - 1.0 if prev_close > 0 else float("nan")
    avg_volume = volume_vals[max(0, idx - volume_lookback):idx].mean()
    volume_ratio = volume_vals[idx] / avg_volume if avg_volume > 0 else float("nan")
    return float(pct_change), float(volume_ratio)
