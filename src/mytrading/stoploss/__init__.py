"""
止损模块

提供策略级止损条件，包括：
- 价格止损：跌破基准价
- 时间止损：N天不涨
- S1出货信号止损
- 均线止损
- 组合止损
"""
from __future__ import annotations

from mytrading.stoploss.base import PositionInfo, StopLossCondition
from mytrading.stoploss.conditions import (
    PriceStopLoss,
    TimeStopLoss,
    S1StopLoss,
    OpenPriceStopLoss,
    MAStopLoss,
)
from mytrading.stoploss.composite import CompositeStopLoss

__all__ = [
    "PositionInfo",
    "StopLossCondition",
    "PriceStopLoss",
    "TimeStopLoss",
    "S1StopLoss",
    "OpenPriceStopLoss",
    "MAStopLoss",
    "CompositeStopLoss",
]
