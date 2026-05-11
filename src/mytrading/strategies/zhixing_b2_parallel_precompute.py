from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.indicators.zx_lines import compute_zx_lines


def precompute_b2_parallel_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    require_red_layer_uptrend: bool,
) -> dict[str, list[date]]:
    signals: dict[str, list[date]] = {}
    for code, df in data.items():
        dates = _compute_single_stock(df, trading_days, require_red_layer_uptrend)
        if dates:
            signals[code] = dates
    return signals


def _compute_single_stock(
    df: pd.DataFrame,
    trading_days: list[date],
    require_red_layer_uptrend: bool,
) -> list[date]:
    if df.empty:
        return []
    dates = _date_values(df)
    open_vals = df["open"].to_numpy(dtype=float)
    high_vals = df["high"].to_numpy(dtype=float)
    close_vals = df["close"].to_numpy(dtype=float)
    volume_vals = df["volume"].to_numpy(dtype=float)
    white_vals, yellow_vals = _line_values(df, require_red_layer_uptrend)

    out: list[date] = []
    for day in trading_days:
        idx = int(np.searchsorted(dates, day, side="right") - 1)
        if idx < 0 or dates[idx] != day:
            continue
        if not _passes_at(
            idx, open_vals, high_vals, close_vals, volume_vals,
            white_vals, yellow_vals, require_red_layer_uptrend,
        ):
            continue
        out.append(day)
    return out


def _date_values(df: pd.DataFrame) -> np.ndarray:
    if df["date"].dtype == "object":
        return pd.to_datetime(df["date"]).dt.date.to_numpy()
    return pd.to_datetime(df["date"]).dt.date.to_numpy()


def _line_values(
    df: pd.DataFrame,
    require_red_layer_uptrend: bool,
) -> tuple[np.ndarray | None, np.ndarray | None]:
    if not require_red_layer_uptrend:
        return None, None
    white, yellow = compute_zx_lines(df)
    return white.to_numpy(dtype=float), yellow.to_numpy(dtype=float)


def _passes_at(
    idx: int,
    open_vals: np.ndarray,
    high_vals: np.ndarray,
    close_vals: np.ndarray,
    volume_vals: np.ndarray,
    white_vals: np.ndarray | None,
    yellow_vals: np.ndarray | None,
    require_red_layer_uptrend: bool,
) -> bool:
    if idx + 1 < 10:
        return False
    if require_red_layer_uptrend and not _red_layer_ok(idx, close_vals, white_vals, yellow_vals):
        return False
    today_pct, today_vol = _bull_stats(idx, close_vals, volume_vals)
    if not _qualifying_bull(idx, open_vals, high_vals, close_vals, today_pct, today_vol):
        return False
    first_idx = _find_first_bull(idx, open_vals, high_vals, close_vals, volume_vals)
    if first_idx is None:
        return False
    cons_ratio = _consolidation_volume_ratio(first_idx, idx, volume_vals)
    center_shift = close_vals[idx] / close_vals[first_idx] - 1.0 if close_vals[first_idx] > 0 else np.nan
    return cons_ratio <= 0.85 and np.isfinite(center_shift) and center_shift >= -0.03


def _red_layer_ok(
    idx: int,
    close_vals: np.ndarray,
    white_vals: np.ndarray | None,
    yellow_vals: np.ndarray | None,
) -> bool:
    if white_vals is None or yellow_vals is None:
        return True
    white = white_vals[idx]
    yellow = yellow_vals[idx]
    return np.isfinite(white) and np.isfinite(yellow) and white > yellow and close_vals[idx] > yellow


def _bull_stats(idx: int, close_vals: np.ndarray, volume_vals: np.ndarray) -> tuple[float, float]:
    if idx < 1:
        return np.nan, np.nan
    prev_close = close_vals[idx - 1]
    pct_change = close_vals[idx] / prev_close - 1.0 if prev_close > 0 else np.nan
    avg_vol = volume_vals[max(0, idx - 5):idx].mean()
    volume_ratio = volume_vals[idx] / avg_vol if avg_vol > 0 else np.nan
    return float(pct_change), float(volume_ratio)


def _qualifying_bull(
    idx: int,
    open_vals: np.ndarray,
    high_vals: np.ndarray,
    close_vals: np.ndarray,
    pct_change: float,
    volume_ratio: float,
) -> bool:
    if close_vals[idx] <= open_vals[idx]:
        return False
    if not (np.isfinite(pct_change) and pct_change >= 0.04):
        return False
    if not (np.isfinite(volume_ratio) and volume_ratio >= 1.5):
        return False
    body_top = max(open_vals[idx], close_vals[idx])
    upper_wick_pct = (high_vals[idx] - body_top) / body_top if body_top > 0 else np.inf
    return upper_wick_pct <= 0.02


def _find_first_bull(
    today_idx: int,
    open_vals: np.ndarray,
    high_vals: np.ndarray,
    close_vals: np.ndarray,
    volume_vals: np.ndarray,
) -> int | None:
    for idx in range(today_idx - 2, max(0, today_idx - 8) - 1, -1):
        pct, ratio = _bull_stats(idx, close_vals, volume_vals)
        if _qualifying_bull(idx, open_vals, high_vals, close_vals, pct, ratio):
            return idx
    return None


def _consolidation_volume_ratio(first_idx: int, today_idx: int, volume_vals: np.ndarray) -> float:
    first_volume = volume_vals[first_idx]
    if first_volume <= 0:
        return np.inf
    middle = volume_vals[first_idx + 1:today_idx]
    if len(middle) == 0:
        return 0.0
    return float(middle.max() / first_volume)
