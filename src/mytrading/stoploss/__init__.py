"""
止损模块

提供策略级止损条件，包括：
- 价格止损：跌破基准价
- 时间止损：N天不涨
- S1出货信号止损
- 均线止损
- 放飞止盈：盈利后按回撤退出
- 组合止损
"""
from __future__ import annotations

from mytrading.stoploss.base import PositionInfo, StopLossCondition
from mytrading.stoploss.conditions import (
    PriceStopLoss,
    TickStopLoss,
    TimeStopLoss,
    S1StopLoss,
    OpenPriceStopLoss,
)
from mytrading.stoploss.trailing import (
    MAStopLoss,
    TrailingStopLoss,
)
from mytrading.stoploss.composite import CompositeStopLoss
from mytrading.stoploss.yellow_line import YellowLineConfirmStopLoss


def build_all_stop_loss() -> StopLossCondition:
    """
    构建全量止损组合（价格/时间/S1/开盘价/均线）

    Returns
    -------
    StopLossCondition
        组合止损条件
    """
    return CompositeStopLoss([
        PriceStopLoss(buffer_pct=0.01, use_close=True),
        TimeStopLoss(max_days=3, min_profit=0.0),
        S1StopLoss(volume_ratio=2.0, drop_pct=0.03),
        OpenPriceStopLoss(use_close=True),
        MAStopLoss(ma_period=20, use_close=True),
    ])


__all__ = [
    "PositionInfo",
    "StopLossCondition",
    "PriceStopLoss",
    "TickStopLoss",
    "TimeStopLoss",
    "S1StopLoss",
    "OpenPriceStopLoss",
    "MAStopLoss",
    "TrailingStopLoss",
    "CompositeStopLoss",
    "YellowLineConfirmStopLoss",
    "build_all_stop_loss",
]
