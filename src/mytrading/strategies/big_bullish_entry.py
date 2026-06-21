from __future__ import annotations

import numpy as np
import pandas as pd


def entry_signal_history(hist: pd.DataFrame, confirm_days: int) -> pd.DataFrame:
    if confirm_days <= 0:
        return hist
    signal_end = len(hist) - confirm_days
    if signal_end <= 0:
        return hist.iloc[0:0]
    return hist.iloc[:signal_end]


def entry_confirmation_passes(
    hist: pd.DataFrame,
    confirm_days: int,
    *,
    low_buffer: float,
    volume_max_ratio: float | None,
    require_reclaim_close: bool,
) -> bool:
    if confirm_days <= 0:
        return True
    if len(hist) <= confirm_days:
        return False
    signal_idx = len(hist) - confirm_days - 1
    entry_idx = len(hist) - 1
    return array_confirmation_passes(
        signal_idx,
        entry_idx,
        hist["low"].to_numpy(dtype=float),
        hist["close"].to_numpy(dtype=float),
        hist["volume"].to_numpy(dtype=float),
        low_buffer=low_buffer,
        volume_max_ratio=volume_max_ratio,
        require_reclaim_close=require_reclaim_close,
    )


def array_confirmation_passes(
    signal_idx: int,
    entry_idx: int,
    low_vals: np.ndarray,
    close_vals: np.ndarray,
    volume_vals: np.ndarray,
    *,
    low_buffer: float,
    volume_max_ratio: float | None,
    require_reclaim_close: bool,
) -> bool:
    if signal_idx < 0 or entry_idx < signal_idx:
        return False
    if entry_idx == signal_idx:
        return True

    if not _holds_signal_low(signal_idx, entry_idx, low_vals, low_buffer):
        return False
    if not _volume_contracts(signal_idx, entry_idx, volume_vals, volume_max_ratio):
        return False
    if require_reclaim_close and not _reclaims_signal_close(signal_idx, entry_idx, close_vals):
        return False
    return True


def _holds_signal_low(signal_idx: int, entry_idx: int, values: np.ndarray, buffer: float) -> bool:
    signal_low = float(values[signal_idx])
    min_low = _finite_min(values[signal_idx + 1:entry_idx + 1])
    return bool(np.isfinite(signal_low) and np.isfinite(min_low) and min_low >= signal_low * buffer)


def _volume_contracts(
    signal_idx: int,
    entry_idx: int,
    values: np.ndarray,
    max_ratio: float | None,
) -> bool:
    if max_ratio is None:
        return True
    signal_volume = float(values[signal_idx])
    max_volume = _finite_max(values[signal_idx + 1:entry_idx + 1])
    return bool(np.isfinite(signal_volume) and signal_volume > 0 and max_volume <= signal_volume * max_ratio)


def _reclaims_signal_close(signal_idx: int, entry_idx: int, values: np.ndarray) -> bool:
    signal_close = float(values[signal_idx])
    entry_close = float(values[entry_idx])
    return bool(np.isfinite(signal_close) and np.isfinite(entry_close) and entry_close >= signal_close)


def _finite_min(values: np.ndarray) -> float:
    finite = values[np.isfinite(values)]
    return float(finite.min()) if len(finite) else np.nan


def _finite_max(values: np.ndarray) -> float:
    finite = values[np.isfinite(values)]
    return float(finite.max()) if len(finite) else np.nan
