"""
MACD 指标计算模块
"""
from __future__ import annotations

import pandas as pd


def compute_dif(df: pd.DataFrame, fast: int = 12, slow: int = 26) -> pd.Series:
    """
    计算 MACD 指标中的 DIF（差离值）

    DIF = EMA(fast) - EMA(slow)

    Parameters
    ----------
    df : pd.DataFrame
        包含 'close' 列的 K 线数据
    fast : int, default 12
        快速 EMA 周期
    slow : int, default 26
        慢速 EMA 周期

    Returns
    -------
    pd.Series
        DIF 序列
    """
    ema_fast = df["close"].ewm(span=fast, adjust=False).mean()
    ema_slow = df["close"].ewm(span=slow, adjust=False).mean()
    return ema_fast - ema_slow


def compute_macd(
    df: pd.DataFrame,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """
    计算完整 MACD 指标

    Parameters
    ----------
    df : pd.DataFrame
        包含 'close' 列的 K 线数据
    fast : int, default 12
        快速 EMA 周期
    slow : int, default 26
        慢速 EMA 周期
    signal : int, default 9
        信号线 EMA 周期

    Returns
    -------
    pd.DataFrame
        原始数据加上 DIF, DEA, MACD 三列
    """
    dif = compute_dif(df, fast=fast, slow=slow)
    dea = dif.ewm(span=signal, adjust=False).mean()
    macd = 2 * (dif - dea)
    return df.assign(DIF=dif, DEA=dea, MACD=macd)
