"""
知行双线复用因子
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators import compute_zx_lines


@dataclass(frozen=True)
class ZhixingLineSnapshot:
    close_price: float
    white_line: float
    yellow_line: float
    price_above_white: bool
    price_above_yellow: bool
    white_above_yellow: bool


def build_zhixing_line_snapshot(
    df: pd.DataFrame,
    *,
    pos: int | None = None,
) -> ZhixingLineSnapshot | None:
    if df.empty:
        return None
    if pos is None:
        pos = len(df) - 1
    if pos < 0 or pos >= len(df):
        return None

    white_line, yellow_line = compute_zx_lines(df)
    close_price = float(df["close"].iloc[pos])
    white_value = float(white_line.iloc[pos])
    yellow_value = float(yellow_line.iloc[pos])
    if not np.isfinite(close_price) or not np.isfinite(white_value):
        return None
    yellow_valid = np.isfinite(yellow_value)

    return ZhixingLineSnapshot(
        close_price=close_price,
        white_line=white_value,
        yellow_line=yellow_value,
        price_above_white=close_price > white_value,
        price_above_yellow=yellow_valid and close_price > yellow_value,
        white_above_yellow=yellow_valid and white_value > yellow_value,
    )


def is_price_above_white(df: pd.DataFrame, *, pos: int | None = None) -> bool:
    snapshot = build_zhixing_line_snapshot(df, pos=pos)
    return bool(snapshot and snapshot.price_above_white)


def is_price_above_yellow(df: pd.DataFrame, *, pos: int | None = None) -> bool:
    snapshot = build_zhixing_line_snapshot(df, pos=pos)
    return bool(snapshot and snapshot.price_above_yellow)


def is_white_above_yellow(df: pd.DataFrame, *, pos: int | None = None) -> bool:
    snapshot = build_zhixing_line_snapshot(df, pos=pos)
    return bool(snapshot and snapshot.white_above_yellow)
