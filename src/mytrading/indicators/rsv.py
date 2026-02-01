"""
RSV (Raw Stochastic Value) 计算模块
"""
from __future__ import annotations

import pandas as pd


def compute_rsv(df: pd.DataFrame, n: int) -> pd.Series:
    """
    计算 RSV（未成熟随机值）

    公式：RSV(N) = 100 × (C - LLV(L,N)) ÷ (HHV(C,N) - LLV(L,N))
    - C 用收盘价最高值 (HHV of close)
    - L 用最低价最低值 (LLV of low)

    Parameters
    ----------
    df : pd.DataFrame
        包含 'close', 'low' 列的 K 线数据
    n : int
        计算周期

    Returns
    -------
    pd.Series
        RSV 序列
    """
    low_n = df["low"].rolling(window=n, min_periods=1).min()
    high_close_n = df["close"].rolling(window=n, min_periods=1).max()
    rsv = (df["close"] - low_n) / (high_close_n - low_n + 1e-9) * 100.0
    return rsv
