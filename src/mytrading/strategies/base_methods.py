# ABOUTME: 策略基类的批量选股和单股选股方法，以及默认的止损/放飞/卖出/entry_context，从 base.py 提取。
"""
StrategyBase 的 mixin 方法：select / select_single / 止损 / 卖出
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from mytrading.stoploss import PositionInfo, StopLossCondition


logger = logging.getLogger(__name__)


def base_select(
    strategy,
    date: pd.Timestamp,
    data: dict[str, pd.DataFrame],
) -> list[str]:
    """
    批量选股（StrategyBase.select 的默认实现）
    """
    picks: list[str] = []
    date_cmp = date.date() if hasattr(date, "date") else date
    target_ts = pd.Timestamp(date).normalize()
    for code, df in data.items():
        # 兼容 datetime.date 和 pd.Timestamp 两种日期格式
        if df["date"].dtype == "object":
            sample = df["date"].dropna().iloc[0] if df["date"].notna().any() else None
            if isinstance(sample, str):
                converted = pd.to_datetime(df["date"], errors="coerce")
                hist = df[converted <= pd.Timestamp(date)]
            else:
                hist = df[df["date"] <= date_cmp]
        else:
            hist = df[df["date"] <= pd.Timestamp(date)]
        if hist.empty:
            continue
        if pd.Timestamp(hist["date"].iloc[-1]).normalize() != target_ts:
            continue
        if not _latest_bar_is_tradable(hist):
            continue
        hist = strategy._prepare_history(hist)
        try:
            if strategy._passes_filters(hist):
                picks.append(code)
        except Exception as e:
            strategy.logger.debug(f"Stock {code} filtered out due to: {e}")
    return picks


def base_select_single(strategy, hist: pd.DataFrame) -> bool:
    """
    单支股票选股（StrategyBase.select_single 的默认实现）
    """
    if hist.empty:
        return False
    if not _latest_bar_is_tradable(hist):
        return False
    hist = strategy._prepare_history(hist)
    try:
        return strategy._passes_filters(hist)
    except Exception as e:
        strategy.logger.debug(f"Stock filtered out due to: {e}")
        return False


def _latest_bar_is_tradable(hist: pd.DataFrame) -> bool:
    latest = hist.iloc[-1]
    for column in ("volume", "amount"):
        if column not in latest.index:
            continue
        value = pd.to_numeric(pd.Series([latest[column]]), errors="coerce").iloc[0]
        if pd.isna(value):
            continue
        if float(value) <= 1.0:
            return False
    return True


def base_get_stop_loss() -> StopLossCondition:
    """返回默认全量止损组合。"""
    from mytrading.stoploss import build_all_stop_loss

    return build_all_stop_loss()


def base_get_profit_runner() -> StopLossCondition:
    """返回默认放飞条件。"""
    from mytrading.stoploss import TrailingStopLoss

    return TrailingStopLoss(activate_profit=0.06, pullback_pct=0.03, use_close=True)


def base_get_sell_signal(
    position: PositionInfo,
    current_bar: pd.Series,
    history: pd.DataFrame,
) -> tuple[bool, str]:
    """默认不产生策略级卖出信号。"""
    return False, ""


def base_get_entry_context(hist: pd.DataFrame) -> dict:
    """返回买入时的上下文信息（用于止损计算）。"""
    return {
        "entry_low": float(hist["low"].iloc[-1]),
        "entry_open": float(hist["open"].iloc[-1]),
    }
