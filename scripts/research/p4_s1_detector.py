"""日线 S1/S2 识别器；所有字段只使用当前 K 线及之前数据。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from mytrading.indicators import compute_bbi, compute_zx_lines


def add_s1_fields(frame: pd.DataFrame) -> pd.DataFrame:
    """返回带 S1 基线字段的副本，避免把未来数据带入信号。"""
    out = frame.copy()
    close = pd.to_numeric(out["close"], errors="coerce")
    open_ = pd.to_numeric(out["open"], errors="coerce")
    high = pd.to_numeric(out["high"], errors="coerce")
    low = pd.to_numeric(out["low"], errors="coerce")
    volume = pd.to_numeric(out["volume"], errors="coerce")
    prior_close = close.shift(20)
    prior_volume = volume.shift(1).rolling(20, min_periods=20)
    high_60 = close.rolling(60, min_periods=60).max()
    body = (open_ - close) / open_.replace(0, np.nan)
    span = (high - low).replace(0, np.nan)
    close_location = (close - low) / span
    out["s1_acceleration"] = close / prior_close - 1
    out["s1_high_position"] = close / high_60
    out["s1_volume_ratio"] = volume / prior_volume.median().replace(0, np.nan)
    out["s1_body_drop"] = body
    out["s1_close_location"] = close_location
    out["heavy_red"] = (
        (out["s1_volume_ratio"] >= 2.0)
        & (close <= open_ * .97)
        & (close <= low + span * .4)
        & (span > 0)
    ).fillna(False)
    out["s1"] = (close >= prior_close * 1.20) & (close >= high_60 * .95) & out.heavy_red
    out["below_bbi"] = close < compute_bbi(out)
    out["below_zxdq"] = close < compute_zx_lines(out)[0]
    return out


def s1_flag(frame: pd.DataFrame, index: int) -> bool:
    """按位置读取已计算的 S1 标记。"""
    return bool(frame.iloc[index].get("s1", False))
