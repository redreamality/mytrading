"""
BBI (Bull and Bear Index) 指标计算模块
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_bbi(df: pd.DataFrame) -> pd.Series:
    """
    计算 BBI（多空指标）

    BBI = (MA3 + MA6 + MA12 + MA24) / 4

    Parameters
    ----------
    df : pd.DataFrame
        包含 'close' 列的 K 线数据

    Returns
    -------
    pd.Series
        BBI 序列
    """
    ma3 = df["close"].rolling(3).mean()
    ma6 = df["close"].rolling(6).mean()
    ma12 = df["close"].rolling(12).mean()
    ma24 = df["close"].rolling(24).mean()
    return (ma3 + ma6 + ma12 + ma24) / 4


def bbi_deriv_uptrend(
    bbi: pd.Series,
    *,
    min_window: int,
    max_window: int | None = None,
    q_threshold: float = 0.0,
) -> bool:
    """
    判断 BBI 是否"整体上升"。

    令最新交易日为 T，在区间 [T-w+1, T]（w 自适应，w >= min_window 且 <= max_window）
    内，先将 BBI 归一化：BBI_norm(t) = BBI(t) / BBI(T-w+1)。

    再计算一阶差分 Δ(t) = BBI_norm(t) - BBI_norm(t-1)。
    若 Δ(t) 的前 q_threshold 分位数 >= 0，则认为该窗口通过；只要存在
    **最长** 满足条件的窗口即可返回 True。q_threshold=0 时退化为
    "全程单调不降"（旧版行为）。

    Parameters
    ----------
    bbi : pd.Series
        BBI 序列（最新值在最后一位）
    min_window : int
        检测窗口的最小长度
    max_window : int | None
        检测窗口的最大长度；None 表示不设上限
    q_threshold : float, default 0.0
        允许一阶差分为负的比例（0 <= q_threshold <= 1）

    Returns
    -------
    bool
        是否满足上升趋势条件
    """
    if not 0.0 <= q_threshold <= 1.0:
        raise ValueError("q_threshold 必须位于 [0, 1] 区间内")

    bbi = bbi.dropna()
    if len(bbi) < min_window:
        return False

    longest = min(len(bbi), max_window or len(bbi))

    # 自最长窗口向下搜索，找到任一满足条件的区间即通过
    for w in range(longest, min_window - 1, -1):
        seg = bbi.iloc[-w:]  # 区间 [T-w+1, T]
        norm = seg / seg.iloc[0]  # 归一化
        diffs = np.diff(norm.values)  # 一阶差分
        if np.quantile(diffs, q_threshold) >= 0:
            return True
    return False
