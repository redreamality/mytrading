"""
知行线（ZX Lines）指标计算模块

双线：短期线（白线 ZXDQ）、长期线（黄线 ZXDKX）
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_zx_lines(
    df: pd.DataFrame,
    m1: int = 14,
    m2: int = 28,
    m3: int = 57,
    m4: int = 114,
) -> tuple[pd.Series, pd.Series]:
    """
    计算知行线指标

    Returns
    -------
    tuple[pd.Series, pd.Series]
        (ZXDQ, ZXDKX)
        - ZXDQ = EMA(EMA(C,10),10) - 短期线
        - ZXDKX = (MA(C,m1)+MA(C,m2)+MA(C,m3)+MA(C,m4))/4 - 长期线
    """
    close = df["close"].astype(float)
    zxdq = close.ewm(span=10, adjust=False).mean().ewm(span=10, adjust=False).mean()

    ma1 = close.rolling(window=m1, min_periods=m1).mean()
    ma2 = close.rolling(window=m2, min_periods=m2).mean()
    ma3 = close.rolling(window=m3, min_periods=m3).mean()
    ma4 = close.rolling(window=m4, min_periods=m4).mean()
    zxdkx = (ma1 + ma2 + ma3 + ma4) / 4.0
    return zxdq, zxdkx


def last_valid_ma_cross_up(
    close: pd.Series,
    ma: pd.Series,
    lookback_n: int | None = None,
) -> int | None:
    """
    查找"有效上穿 MA"的最后一个交易日 T（close[T-1] < ma[T-1] 且 close[T] >= ma[T]）

    Parameters
    ----------
    close : pd.Series
        收盘价序列
    ma : pd.Series
        均线序列
    lookback_n : int | None
        仅在最近 N 根内查找；None 则全历史

    Returns
    -------
    int | None
        整数位置（iloc 用）；未找到返回 None
    """
    n = len(close)
    start = 1  # 至少要从 1 起，因为要看 T-1
    if lookback_n is not None:
        start = max(start, n - lookback_n)

    # 自后向前找最后一次有效上穿
    for i in range(n - 1, start - 1, -1):
        if i - 1 < 0:
            continue
        c_prev, c_now = close.iloc[i - 1], close.iloc[i]
        m_prev, m_now = ma.iloc[i - 1], ma.iloc[i]
        if pd.notna(c_prev) and pd.notna(c_now) and pd.notna(m_prev) and pd.notna(m_now):
            if c_prev < m_prev and c_now >= m_now:
                return i
    return None


def zx_condition_at_positions(
    df: pd.DataFrame,
    *,
    require_close_gt_long: bool = True,
    require_short_gt_long: bool = True,
    pos: int | None = None,
) -> bool:
    """
    在指定位置检查知行条件

    Parameters
    ----------
    df : pd.DataFrame
        K 线数据
    require_close_gt_long : bool, default True
        是否要求收盘 > 长期线
    require_short_gt_long : bool, default True
        是否要求短期线 > 长期线
    pos : int | None
        检查的 iloc 位置；None 表示当日（最后一行）

    Returns
    -------
    bool
        是否满足知行条件
    """
    if df.empty:
        return False
    zxdq, zxdkx = compute_zx_lines(df)
    if pos is None:
        pos = len(df) - 1

    if pos < 0 or pos >= len(df):
        return False

    s = float(zxdq.iloc[pos])
    l_val = float(zxdkx.iloc[pos]) if pd.notna(zxdkx.iloc[pos]) else float("nan")
    c = float(df["close"].iloc[pos])

    if not np.isfinite(l_val) or not np.isfinite(s):
        return False

    if require_close_gt_long and not (c > l_val):
        return False
    if require_short_gt_long and not (s > l_val):
        return False
    return True
