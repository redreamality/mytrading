"""
黄色层利润管理因子
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from mytrading.stoploss import PositionInfo, S1StopLoss


@dataclass(frozen=True)
class ReleaseProfitSnapshot:
    triggered: bool
    peak_price: float
    trail_price: float
    close_price: float


@dataclass(frozen=True)
class S1ExitSnapshot:
    triggered: bool
    reason: str


@dataclass(frozen=True)
class DripExitSnapshot:
    triggered: bool
    volume_ratio: float
    ladder_ratio: float


def evaluate_release_profit(
    position: PositionInfo,
    history: pd.DataFrame,
    *,
    activate_profit: float,
    pullback_pct: float,
) -> ReleaseProfitSnapshot:
    held = _held_history(position, history)
    if held.empty:
        return ReleaseProfitSnapshot(False, 0.0, 0.0, 0.0)
    peak_price = float(held["high"].astype(float).max())
    close_price = float(held["close"].iloc[-1])
    activation_price = position.buy_price * (1 + activate_profit)
    trail_price = peak_price * (1 - pullback_pct)
    triggered = peak_price >= activation_price and close_price < trail_price
    return ReleaseProfitSnapshot(triggered, peak_price, trail_price, close_price)


def evaluate_s1_exit(
    position: PositionInfo,
    current_bar: pd.Series,
    history: pd.DataFrame,
    *,
    volume_ratio: float,
    drop_pct: float,
) -> S1ExitSnapshot:
    s1 = S1StopLoss(volume_ratio=volume_ratio, drop_pct=drop_pct)
    triggered, reason = s1.should_exit(position, current_bar, history)
    return S1ExitSnapshot(triggered, reason)


def evaluate_drip_exit(
    history: pd.DataFrame,
    *,
    volume_ratio_floor: float = 1.8,
    ladder_ratio_floor: float = 0.7,
    ladder_ratio_ceiling: float = 0.85,
) -> DripExitSnapshot:
    if len(history) < 7:
        return DripExitSnapshot(False, 0.0, 0.0)
    first = history.iloc[-2]
    second = history.iloc[-1]
    if not (float(first["close"]) < float(first["open"]) and float(second["close"]) < float(second["open"])):
        return DripExitSnapshot(False, 0.0, 0.0)
    recent_vol = history["volume"].iloc[-7:-2].astype(float).mean()
    if recent_vol <= 0 or float(first["volume"]) <= 0:
        return DripExitSnapshot(False, 0.0, 0.0)
    volume_ratio = float(first["volume"]) / recent_vol
    ladder_ratio = float(second["volume"]) / float(first["volume"])
    same_height = abs(float(second["high"]) - float(first["high"])) / max(float(first["high"]), 1e-9) <= 0.02
    triggered = (
        volume_ratio >= volume_ratio_floor
        and ladder_ratio_floor <= ladder_ratio <= ladder_ratio_ceiling
        and same_height
    )
    return DripExitSnapshot(triggered, volume_ratio, ladder_ratio)


def _held_history(position: PositionInfo, history: pd.DataFrame) -> pd.DataFrame:
    if history.empty:
        return history
    if history["date"].dtype == "object":
        return history[history["date"] >= position.buy_date]
    return history[history["date"] >= pd.Timestamp(position.buy_date)]
