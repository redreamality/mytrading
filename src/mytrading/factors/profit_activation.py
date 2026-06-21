"""卖出策略的利润激活门槛。"""
from __future__ import annotations

import pandas as pd

from mytrading.stoploss import PositionInfo

DEFAULT_POST_RISE_EXIT_ACTIVATE_PROFIT = 0.03


def post_rise_exit_activated(
    position: PositionInfo,
    history: pd.DataFrame,
    *,
    activate_profit: float = DEFAULT_POST_RISE_EXIT_ACTIVATE_PROFIT,
) -> bool:
    if activate_profit <= 0:
        return True
    if position.buy_price <= 0:
        return False

    held = _held_history(position, history)
    if "close" not in held:
        return False
    closes = pd.to_numeric(held["close"], errors="coerce").dropna()
    if closes.empty:
        return False

    peak_return = float(closes.max()) / float(position.buy_price) - 1.0
    return peak_return >= activate_profit


def _held_history(position: PositionInfo, history: pd.DataFrame) -> pd.DataFrame:
    if history.empty:
        return history
    if history["date"].dtype == "object":
        return history[history["date"] >= position.buy_date]
    return history[history["date"] >= pd.Timestamp(position.buy_date)]
