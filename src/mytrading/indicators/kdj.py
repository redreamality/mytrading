# ABOUTME: KDJ 指标计算模块，提供 KDJ 随机指标计算和超卖验证。使用 scipy.signal.lfilter 向量化实现 EMA 递推。
"""
KDJ 指标计算模块
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_kdj(df: pd.DataFrame, n: int = 9) -> pd.DataFrame:
    """
    计算 KDJ 指标（随机指标）

    使用 scipy.signal.lfilter 向量化 EMA 递推公式：
    K[i] = 2/3 * K[i-1] + 1/3 * RSV[i]，初始 K[0] = 50。
    D 同理对 K 做 EMA 平滑，J = 3K - 2D。

    Parameters
    ----------
    df : pd.DataFrame
        包含 'high', 'low', 'close' 列的 K 线数据
    n : int, default 9
        RSV 计算周期

    Returns
    -------
    pd.DataFrame
        原始数据加上 K, D, J 三列
    """
    if df.empty:
        return df.assign(K=np.nan, D=np.nan, J=np.nan)

    low_n = df["low"].rolling(window=n, min_periods=1).min()
    high_n = df["high"].rolling(window=n, min_periods=1).max()
    rsv = (df["close"] - low_n) / (high_n - low_n + 1e-9) * 100

    # 向量化实现：K[i] = 2/3 * K[i-1] + 1/3 * RSV[i], K[0] = 50
    # 使用 scipy.signal.lfilter (IIR 滤波器) 替代 Python for 循环
    # b=[1/3], a=[1, -2/3] => y[i] = (1/3)*x[i] + (2/3)*y[i-1]
    # 将 x[0] 设为 150 使首项输出 (1/3)*150 = 50
    from scipy.signal import lfilter

    rsv_for_k = rsv.values.copy()
    rsv_for_k[0] = 150.0
    K = lfilter([1 / 3], [1, -2 / 3], rsv_for_k)

    k_for_d = K.copy()
    k_for_d[0] = 150.0
    D = lfilter([1 / 3], [1, -2 / 3], k_for_d)

    J = 3 * K - 2 * D
    return df.assign(K=K, D=D, J=J)


def validate_kdj_oversold(
    kdj: pd.DataFrame,
    j_threshold: float,
    j_q_threshold: float,
    max_window: int,
) -> bool:
    """
    统一的 KDJ 超卖验证逻辑

    验证条件（满足其一即可）：
    - J 值 < j_threshold（绝对阈值）
    - J 值 <= 历史 max_window 周期的 j_q_threshold 分位数

    Parameters
    ----------
    kdj : pd.DataFrame
        包含 'J' 列的 KDJ 数据
    j_threshold : float
        J 值绝对阈值
    j_q_threshold : float
        J 值分位数阈值 (0-1)
    max_window : int
        计算分位数的历史窗口

    Returns
    -------
    bool
        是否满足超卖条件
    """
    if "J" not in kdj.columns:
        return False

    j_today = float(kdj.iloc[-1]["J"])
    j_window = kdj["J"].tail(max_window).dropna()

    if j_window.empty:
        return False

    j_quantile = float(j_window.quantile(j_q_threshold))
    return j_today < j_threshold or j_today <= j_quantile
