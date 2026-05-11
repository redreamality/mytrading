from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.factors.brick_turn import (
    BrickTurnParams,
    build_brick_colors,
    evaluate_brick_turn_at,
)
from mytrading.indicators.zx_lines import compute_zx_lines


def precompute_brick_turn_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    params: BrickTurnParams,
    require_red_layer_uptrend: bool,
) -> dict[str, list[date]]:
    signals: dict[str, list[date]] = {}
    for code, df in data.items():
        dates = _compute_single_stock(df, trading_days, params, require_red_layer_uptrend)
        if dates:
            signals[code] = dates
    return signals


def _compute_single_stock(
    df: pd.DataFrame,
    trading_days: list[date],
    params: BrickTurnParams,
    require_red_layer_uptrend: bool,
) -> list[date]:
    if df.empty:
        return []
    ordered = df.sort_values("date").reset_index(drop=True)
    dates = pd.to_datetime(ordered["date"]).dt.date.to_numpy()
    open_vals = ordered["open"].to_numpy(dtype=float)
    high_vals = ordered["high"].to_numpy(dtype=float)
    low_vals = ordered["low"].to_numpy(dtype=float)
    close_vals = ordered["close"].to_numpy(dtype=float)
    volume_vals = ordered["volume"].to_numpy(dtype=float)
    colors = build_brick_colors(open_vals, close_vals)
    white_vals, yellow_vals = compute_zx_lines(ordered)
    white_arr = white_vals.to_numpy(dtype=float)
    yellow_arr = yellow_vals.to_numpy(dtype=float)

    out: list[date] = []
    for day in trading_days:
        idx = int(np.searchsorted(dates, day, side="right") - 1)
        if idx < 0 or dates[idx] != day:
            continue
        if require_red_layer_uptrend and not _red_layer_ok(idx, close_vals, white_arr, yellow_arr):
            continue
        snapshot = evaluate_brick_turn_at(
            idx,
            open_vals,
            high_vals,
            low_vals,
            close_vals,
            volume_vals,
            colors,
            white_arr,
            yellow_arr,
            params=params,
        )
        if snapshot.passed:
            out.append(day)
    return out


def _red_layer_ok(
    idx: int,
    close_vals: np.ndarray,
    white_vals: np.ndarray,
    yellow_vals: np.ndarray,
) -> bool:
    white = white_vals[idx]
    yellow = yellow_vals[idx]
    return bool(np.isfinite(white) and np.isfinite(yellow) and white > yellow and close_vals[idx] > yellow)
