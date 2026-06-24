from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


DEFAULT_S1_LOOKBACK_DAYS = 5
DEFAULT_S1_VOLUME_RATIO = 2.0
DEFAULT_S1_DROP_PCT = 0.03


@dataclass(frozen=True)
class RecentS1GuardSnapshot:
    passed: bool
    lookback_days: int
    hit_index: int | None
    hit_date: str | None


def build_recent_s1_guard_snapshot(
    hist: pd.DataFrame,
    *,
    lookback_days: int,
    volume_ratio: float = DEFAULT_S1_VOLUME_RATIO,
    drop_pct: float = DEFAULT_S1_DROP_PCT,
) -> RecentS1GuardSnapshot:
    flags = recent_s1_flags(hist, volume_ratio=volume_ratio, drop_pct=drop_pct)
    hit_index = recent_s1_index_before_selection(flags, lookback_days)
    if hit_index is None:
        return RecentS1GuardSnapshot(True, lookback_days, None, None)
    return RecentS1GuardSnapshot(False, lookback_days, hit_index, _date_text(hist, hit_index))


def has_recent_s1_before_selection(
    hist: pd.DataFrame,
    *,
    lookback_days: int,
    volume_ratio: float = DEFAULT_S1_VOLUME_RATIO,
    drop_pct: float = DEFAULT_S1_DROP_PCT,
) -> bool:
    flags = recent_s1_flags(hist, volume_ratio=volume_ratio, drop_pct=drop_pct)
    return recent_s1_flags_before_index(flags, len(flags) - 1, lookback_days)


def recent_s1_flags(
    frame: pd.DataFrame,
    *,
    volume_ratio: float = DEFAULT_S1_VOLUME_RATIO,
    drop_pct: float = DEFAULT_S1_DROP_PCT,
) -> np.ndarray:
    flags = np.zeros(len(frame), dtype=bool)
    if len(frame) < 6:
        return flags
    volumes = pd.to_numeric(frame["volume"], errors="coerce").to_numpy(dtype=float)
    opens = pd.to_numeric(frame["open"], errors="coerce").to_numpy(dtype=float)
    closes = pd.to_numeric(frame["close"], errors="coerce").to_numpy(dtype=float)
    for idx in range(5, len(frame)):
        avg_volume = _prior_average_volume(volumes, idx)
        if not np.isfinite(avg_volume) or avg_volume <= 0:
            continue
        if _is_s1_bar(opens[idx], closes[idx], volumes[idx], avg_volume, volume_ratio, drop_pct):
            flags[idx] = True
    return flags


def recent_s1_flags_before_index(flags: np.ndarray, idx: int, lookback_days: int) -> bool:
    if lookback_days <= 0 or idx <= 0:
        return False
    start = max(0, idx - lookback_days)
    return bool(np.any(flags[start:idx]))


def recent_s1_index_before_selection(flags: np.ndarray, lookback_days: int) -> int | None:
    if lookback_days <= 0 or len(flags) <= 1:
        return None
    start = max(0, len(flags) - 1 - lookback_days)
    hits = np.flatnonzero(flags[start : len(flags) - 1])
    return None if len(hits) == 0 else int(start + hits[-1])


def _prior_average_volume(volumes: np.ndarray, idx: int) -> float:
    prior = volumes[idx - 5 : idx]
    prior = prior[np.isfinite(prior)]
    return float(prior.mean()) if len(prior) > 0 else float("nan")


def _is_s1_bar(
    open_price: float,
    close_price: float,
    volume: float,
    avg_volume: float,
    volume_ratio: float,
    drop_pct: float,
) -> bool:
    if not all(np.isfinite(v) for v in (open_price, close_price, volume)):
        return False
    if open_price <= 0 or volume / avg_volume < volume_ratio:
        return False
    return bool((open_price - close_price) / open_price >= drop_pct)


def _date_text(hist: pd.DataFrame, idx: int) -> str | None:
    if "date" not in hist.columns:
        return None
    return str(hist["date"].iloc[idx])
