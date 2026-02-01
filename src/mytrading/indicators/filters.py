"""
通用过滤条件模块
"""
from __future__ import annotations

import pandas as pd


def passes_day_constraints_today(
    df: pd.DataFrame,
    pct_limit: float = 0.02,
    amp_limit: float = 0.07,
) -> bool:
    """
    所有战法的统一当日过滤

    条件：
    1) 当前交易日相较于前一日涨跌幅 < pct_limit（绝对值）
    2) 当日振幅（High-Low 相对 Low） < amp_limit

    Parameters
    ----------
    df : pd.DataFrame
        K 线数据
    pct_limit : float, default 0.02
        涨跌幅限制（绝对值）
    amp_limit : float, default 0.07
        振幅限制

    Returns
    -------
    bool
        是否通过当日约束
    """
    if len(df) < 2:
        return False
    last = df.iloc[-1]
    prev = df.iloc[-2]
    close_today = float(last["close"])
    close_yest = float(prev["close"])
    high_today = float(last["high"])
    low_today = float(last["low"])
    if close_yest <= 0 or low_today <= 0:
        return False
    pct_chg = abs(close_today / close_yest - 1.0)
    amplitude = (high_today - low_today) / low_today
    return (pct_chg < pct_limit) and (amplitude < amp_limit)
