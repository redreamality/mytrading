"""
B1 基础因子
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators import (
    bbi_deriv_uptrend,
    compute_bbi,
    compute_dif,
    compute_kdj,
)


@dataclass(frozen=True)
class KDJExtremeSnapshot:
    passed: bool
    j_value: float
    j_quantile: float


@dataclass(frozen=True)
class B1SetupSnapshot:
    passed: bool
    close_price: float
    low_price: float
    bbi_value: float
    bbi_direction: str
    bbi_distance_pct: float
    j_value: float
    j_quantile: float
    dif_value: float
    stop_price: float
    target_price: float
    reward_risk: float
    range_ok: bool
    bbi_ok: bool
    bbi_flat_or_up: bool
    near_bbi: bool
    kdj_ok: bool
    reward_risk_ok: bool


def build_kdj_extreme_snapshot(
    kdj: pd.DataFrame,
    *,
    lookback_n: int,
    j_threshold: float,
    j_q_threshold: float,
) -> KDJExtremeSnapshot:
    if "J" not in kdj.columns or kdj.empty:
        return KDJExtremeSnapshot(False, float("nan"), float("nan"))

    j_value = float(kdj["J"].iloc[-1])
    j_window = kdj["J"].tail(lookback_n).dropna()
    if j_window.empty:
        return KDJExtremeSnapshot(False, j_value, float("nan"))

    j_quantile = float(j_window.quantile(j_q_threshold))
    passed = j_value <= j_threshold
    return KDJExtremeSnapshot(passed, j_value, j_quantile)


def build_b1_setup_snapshot(
    hist: pd.DataFrame,
    *,
    bbi_min_window: int,
    max_window: int,
    price_range_pct: float,
    bbi_q_threshold: float,
    j_threshold: float,
    j_q_threshold: float,
    bbi_near_pct: float = 0.03,
    stop_buffer_pct: float = 0.015,
    min_reward_risk: float = 3.0,
    target_lookback: int = 60,
    bbi_flat_tolerance_pct: float = 0.003,
) -> B1SetupSnapshot:
    snapshot = hist.tail(max_window + 20).copy()
    if snapshot.empty:
        return _empty_snapshot()

    close_price = float(snapshot["close"].iloc[-1])
    low_price = float(snapshot["low"].iloc[-1])
    range_window = snapshot.tail(max_window)
    high = float(range_window["close"].max())
    low = float(range_window["close"].min())
    range_ok = low > 0 and (high / low - 1) <= price_range_pct

    snapshot["BBI"] = compute_bbi(snapshot)
    snapshot["DIF"] = compute_dif(snapshot)
    kdj = compute_kdj(snapshot)

    bbi_value = float(snapshot["BBI"].iloc[-1])
    dif_value = float(snapshot["DIF"].iloc[-1])
    bbi_direction = _bbi_direction(snapshot["BBI"], bbi_flat_tolerance_pct)
    bbi_ok = bbi_deriv_uptrend(
        snapshot["BBI"],
        min_window=bbi_min_window,
        max_window=max_window,
        q_threshold=bbi_q_threshold,
    )
    kdj_snapshot = build_kdj_extreme_snapshot(
        kdj,
        lookback_n=max_window,
        j_threshold=j_threshold,
        j_q_threshold=j_q_threshold,
    )
    bbi_distance_pct = _safe_distance(close_price, bbi_value)
    bbi_flat_or_up = bbi_direction in {"up", "flat"}
    near_bbi = np.isfinite(bbi_distance_pct) and abs(bbi_distance_pct) <= bbi_near_pct
    stop_price = low_price - 0.05
    target_price = _target_price(snapshot, target_lookback)
    reward_risk = _reward_risk(close_price, stop_price, target_price)
    reward_risk_ok = np.isfinite(reward_risk) and reward_risk >= min_reward_risk
    kdj_ok = kdj_snapshot.passed
    passed = range_ok and bbi_ok and bbi_flat_or_up and near_bbi and kdj_ok and reward_risk_ok
    return B1SetupSnapshot(
        passed=passed,
        close_price=close_price,
        low_price=low_price,
        bbi_value=bbi_value,
        bbi_direction=bbi_direction,
        bbi_distance_pct=bbi_distance_pct,
        j_value=kdj_snapshot.j_value,
        j_quantile=kdj_snapshot.j_quantile,
        dif_value=dif_value,
        stop_price=stop_price,
        target_price=target_price,
        reward_risk=reward_risk,
        range_ok=range_ok,
        bbi_ok=bbi_ok,
        bbi_flat_or_up=bbi_flat_or_up,
        near_bbi=near_bbi,
        kdj_ok=kdj_ok,
        reward_risk_ok=reward_risk_ok,
    )


def summarize_b1_setup(snapshot: B1SetupSnapshot) -> list[str]:
    return [
        f"BBI方向 {snapshot.bbi_direction}，收盘价 {snapshot.close_price:.2f} 距 BBI {snapshot.bbi_value:.2f} 为 {snapshot.bbi_distance_pct:.2%}。",
        f"KDJ J 值 {snapshot.j_value:.2f}，硬门槛 13；历史分位参考 {snapshot.j_quantile:.2f}。",
        f"止损 {snapshot.stop_price:.2f}，目标前高 {snapshot.target_price:.2f}，盈亏比 {snapshot.reward_risk:.2f}。",
        f"DIF {snapshot.dif_value:.3f} 仅作趋势评分参考。",
    ]


def score_b1_setup(snapshot: B1SetupSnapshot) -> float:
    if not np.isfinite(snapshot.bbi_value) or snapshot.bbi_value <= 0:
        return 0.0
    pullback_score = max(0.0, 1 - abs(snapshot.bbi_distance_pct)) * 10
    j_score = max(0.0, 13 - snapshot.j_value)
    rr_score = min(max(snapshot.reward_risk, 0.0), 8.0)
    dif_score = max(snapshot.dif_value, 0.0) * 10
    return j_score + pullback_score + rr_score + dif_score


def _empty_snapshot() -> B1SetupSnapshot:
    nan = float("nan")
    return B1SetupSnapshot(False, nan, nan, nan, "unknown", nan, nan, nan, nan, nan, nan, nan, False, False, False, False, False, False)


def _bbi_direction(bbi: pd.Series, tolerance_pct: float) -> str:
    valid = bbi.dropna()
    if len(valid) < 2:
        return "unknown"
    current = float(valid.iloc[-1])
    previous = float(valid.iloc[-2])
    eps = abs(current) * tolerance_pct
    diff = current - previous
    if diff > eps:
        return "up"
    if diff < -eps:
        return "down"
    return "flat"


def _safe_distance(close_price: float, bbi_value: float) -> float:
    if not np.isfinite(bbi_value) or bbi_value <= 0:
        return float("nan")
    return close_price / bbi_value - 1


def _target_price(snapshot: pd.DataFrame, target_lookback: int) -> float:
    prior = snapshot["high"].iloc[:-1].tail(target_lookback).dropna()
    return float(prior.max()) if not prior.empty else float("nan")


def _reward_risk(close_price: float, stop_price: float, target_price: float) -> float:
    risk = close_price - stop_price
    reward = target_price - close_price
    if risk <= 0 or reward <= 0:
        return float("nan")
    return reward / risk
