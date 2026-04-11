# ABOUTME: 中小机构建仓法的周线过滤和日线B1触发逻辑，从 inst_accumulation.py 提取。
"""
InstAccumulation 过滤器：周线格局 + 日线 B1 触发
"""
from __future__ import annotations

import pandas as pd


def to_weekly(hist: pd.DataFrame) -> pd.DataFrame:
    """将日线聚合成周线（W-FRI），用于周线格局过滤。"""
    weekly = (
        hist.set_index("date")
        .resample("W-FRI")
        .agg(
            {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            }
        )
        .dropna(subset=["close"])
        .reset_index()
    )
    return weekly


def weekly_filter(
    hist: pd.DataFrame,
    *,
    weekly_fast: int,
    weekly_slow: int,
    weekly_slope_weeks: int,
    weekly_volume_window: int,
    weekly_spike_lookback: int,
    weekly_spike_ratio: float,
) -> bool:
    """周线趋势+量能过滤。"""
    weekly = to_weekly(hist)
    min_weeks = max(
        weekly_slow + weekly_slope_weeks + 1,
        weekly_volume_window,
    )
    if len(weekly) < min_weeks:
        return False

    close = weekly["close"]
    ema_fast = close.ewm(span=weekly_fast, adjust=False).mean()
    ema_slow = close.ewm(span=weekly_slow, adjust=False).mean()

    # 周线方向：允许回调到快线下方，但不能跌破慢线
    if not (
        float(close.iloc[-1]) >= float(ema_slow.iloc[-1])
        and float(ema_fast.iloc[-1]) >= float(ema_slow.iloc[-1])
    ):
        return False
    slope_ref = float(ema_slow.iloc[-1 - weekly_slope_weeks])
    if float(ema_slow.iloc[-1]) <= slope_ref:
        return False

    # 大资金布局代理：近 lookback 周出现倍量周
    min_periods = max(5, weekly_volume_window // 2)
    vol_ma = weekly["volume"].rolling(
        weekly_volume_window,
        min_periods=min_periods,
    ).mean().shift(1)
    recent_weekly = weekly.tail(weekly_spike_lookback)
    recent_vol_ma = vol_ma.tail(len(recent_weekly))
    vol_ratio = recent_weekly["volume"] / recent_vol_ma
    has_spike = bool((vol_ratio >= weekly_spike_ratio).fillna(False).any())
    return has_spike


def daily_b1_trigger(
    hist: pd.DataFrame,
    *,
    daily_pullback_window: int,
    daily_pullback_pct: float,
    daily_volume_ratio: float,
) -> bool:
    """日线B1触发：回调后放量阳线。"""
    # 需要最近窗口 + 5 日量能参考
    if len(hist) < daily_pullback_window + 6:
        return False

    today = hist.iloc[-1]
    prev = hist.iloc[-2]
    ref = hist.tail(daily_pullback_window + 1)
    recent_high = float(ref["high"].iloc[:-1].max())
    if recent_high <= 0:
        return False

    close_today = float(today["close"])
    open_today = float(today["open"])
    close_prev = float(prev["close"])

    pullback = (recent_high - close_today) / recent_high
    if pullback < daily_pullback_pct:
        return False

    # 回撤后阳线反包 + 当日量能放大
    if not (close_today > open_today and close_today > close_prev):
        return False
    vol_ref = float(hist["volume"].iloc[-6:-1].mean())
    if vol_ref <= 0:
        return False
    vol_ratio = float(today["volume"]) / vol_ref
    return vol_ratio >= daily_volume_ratio
