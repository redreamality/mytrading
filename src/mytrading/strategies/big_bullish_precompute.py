from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.strategies.big_bullish_entry import array_confirmation_passes
from mytrading.strategies.big_bullish_precompute_bar import bar_passes
from mytrading.strategies.big_bullish_precompute_quality import build_quality_arrays


def precompute_big_bullish_signals(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    up_pct_threshold: float,
    upper_wick_pct_max: float,
    vol_lookback_n: int,
    vol_multiple: float,
    min_history: int,
    require_bullish_close: bool,
    ignore_zero_volume: bool,
    close_lt_zxdq_mult: float,
    line_source: str = "zxdq",
    vol_multiple_max: float | None = None,
    max_kdj_j: float | None = None,
    prev_j_max: float | None = None,
    prev_j_lookback: int = 10,
    require_j_turn_up: bool = False,
    require_zhixing_right_side: bool = False,
    price_position_lookback: int = 120,
    max_price_position: float | None = None,
    entry_confirm_days: int = 0,
    entry_low_buffer: float = 0.98,
    entry_volume_max_ratio: float | None = None,
    entry_require_reclaim_close: bool = False,
) -> dict[str, list[date]]:
    if not trading_days:
        return {}

    signals: dict[str, list[date]] = {}
    for code, df in data.items():
        per_stock = _compute_single_stock(
            df,
            trading_days,
            up_pct_threshold=up_pct_threshold,
            upper_wick_pct_max=upper_wick_pct_max,
            vol_lookback_n=vol_lookback_n,
            vol_multiple=vol_multiple,
            min_history=min_history,
            require_bullish_close=require_bullish_close,
            ignore_zero_volume=ignore_zero_volume,
            close_lt_zxdq_mult=close_lt_zxdq_mult,
            line_source=line_source,
            vol_multiple_max=vol_multiple_max,
            max_kdj_j=max_kdj_j,
            prev_j_max=prev_j_max,
            prev_j_lookback=prev_j_lookback,
            require_j_turn_up=require_j_turn_up,
            require_zhixing_right_side=require_zhixing_right_side,
            price_position_lookback=price_position_lookback,
            max_price_position=max_price_position,
            entry_confirm_days=entry_confirm_days,
            entry_low_buffer=entry_low_buffer,
            entry_volume_max_ratio=entry_volume_max_ratio,
            entry_require_reclaim_close=entry_require_reclaim_close,
        )
        if per_stock:
            signals[code] = per_stock
    return signals


def _compute_single_stock(
    df: pd.DataFrame,
    trading_days: list[date],
    *,
    up_pct_threshold: float,
    upper_wick_pct_max: float,
    vol_lookback_n: int,
    vol_multiple: float,
    min_history: int,
    require_bullish_close: bool,
    ignore_zero_volume: bool,
    close_lt_zxdq_mult: float,
    line_source: str,
    vol_multiple_max: float | None,
    max_kdj_j: float | None,
    prev_j_max: float | None,
    prev_j_lookback: int,
    require_j_turn_up: bool,
    require_zhixing_right_side: bool,
    price_position_lookback: int,
    max_price_position: float | None,
    entry_confirm_days: int,
    entry_low_buffer: float,
    entry_volume_max_ratio: float | None,
    entry_require_reclaim_close: bool,
) -> list[date]:
    if df.empty:
        return []

    dates = pd.to_datetime(df["date"]).dt.date.to_numpy()
    open_vals = df["open"].to_numpy(dtype=float)
    high_vals = df["high"].to_numpy(dtype=float)
    low_vals = df["low"].to_numpy(dtype=float)
    close_vals = df["close"].to_numpy(dtype=float)
    volume_vals = df["volume"].to_numpy(dtype=float)
    need_len = max(min_history, vol_lookback_n + 2)
    quality_arrays = build_quality_arrays(
        df,
        line_source=line_source,
        prev_j_lookback=prev_j_lookback,
        price_position_lookback=price_position_lookback,
    )

    out: list[date] = []
    for day in trading_days:
        idx = int(np.searchsorted(dates, day, side="right") - 1)
        if idx < 0 or dates[idx] != day:
            continue
        signal_idx = idx - entry_confirm_days
        if signal_idx < 0:
            continue
        if bar_passes(
            signal_idx,
            (open_vals, high_vals, low_vals, close_vals, volume_vals),
            quality_arrays,
            need_len=need_len,
            up_pct_threshold=up_pct_threshold,
            upper_wick_pct_max=upper_wick_pct_max,
            vol_lookback_n=vol_lookback_n,
            vol_multiple=vol_multiple,
            require_bullish_close=require_bullish_close,
            ignore_zero_volume=ignore_zero_volume,
            close_lt_zxdq_mult=close_lt_zxdq_mult,
            vol_multiple_max=vol_multiple_max,
            max_kdj_j=max_kdj_j,
            prev_j_max=prev_j_max,
            require_j_turn_up=require_j_turn_up,
            require_zhixing_right_side=require_zhixing_right_side,
            max_price_position=max_price_position,
        ) and array_confirmation_passes(
            signal_idx,
            idx,
            low_vals,
            close_vals,
            volume_vals,
            low_buffer=entry_low_buffer,
            volume_max_ratio=entry_volume_max_ratio,
            require_reclaim_close=entry_require_reclaim_close,
        ):
            out.append(day)
    return out
