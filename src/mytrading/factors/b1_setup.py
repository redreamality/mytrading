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
    validate_kdj_oversold,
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
    bbi_value: float
    j_value: float
    j_quantile: float
    dif_value: float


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
    passed = j_value < j_threshold or j_value <= j_quantile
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
) -> B1SetupSnapshot:
    snapshot = hist.tail(max_window + 20).copy()
    if snapshot.empty:
        return B1SetupSnapshot(False, float("nan"), float("nan"), float("nan"), float("nan"), float("nan"))

    close_price = float(snapshot["close"].iloc[-1])
    range_window = snapshot.tail(max_window)
    high = float(range_window["close"].max())
    low = float(range_window["close"].min())
    range_ok = low > 0 and (high / low - 1) <= price_range_pct

    snapshot["BBI"] = compute_bbi(snapshot)
    snapshot["DIF"] = compute_dif(snapshot)
    kdj = compute_kdj(snapshot)

    bbi_value = float(snapshot["BBI"].iloc[-1])
    dif_value = float(snapshot["DIF"].iloc[-1])
    bbi_ok = bbi_deriv_uptrend(
        snapshot["BBI"],
        min_window=bbi_min_window,
        max_window=max_window,
        q_threshold=bbi_q_threshold,
    )
    kdj_ok = validate_kdj_oversold(
        kdj,
        j_threshold=j_threshold,
        j_q_threshold=j_q_threshold,
        max_window=max_window,
    )
    kdj_snapshot = build_kdj_extreme_snapshot(
        kdj,
        lookback_n=max_window,
        j_threshold=j_threshold,
        j_q_threshold=j_q_threshold,
    )
    passed = range_ok and bbi_ok and kdj_ok and dif_value > 0
    return B1SetupSnapshot(
        passed=passed,
        close_price=close_price,
        bbi_value=bbi_value,
        j_value=kdj_snapshot.j_value,
        j_quantile=kdj_snapshot.j_quantile,
        dif_value=dif_value,
    )


def summarize_b1_setup(snapshot: B1SetupSnapshot) -> list[str]:
    return [
        f"BBI导数维持上升，收盘价 {snapshot.close_price:.2f} 围绕 BBI {snapshot.bbi_value:.2f} 运行。",
        f"KDJ 的 J 值为 {snapshot.j_value:.2f}，参考分位阈值 {snapshot.j_quantile:.2f}。",
        f"DIF 为 {snapshot.dif_value:.3f}，保持在零轴上方支持趋势延续。",
    ]


def score_b1_setup(snapshot: B1SetupSnapshot) -> float:
    if not np.isfinite(snapshot.bbi_value) or snapshot.bbi_value <= 0:
        return 0.0
    pullback_score = max(0.0, 1 - abs(snapshot.close_price - snapshot.bbi_value) / snapshot.bbi_value) * 10
    return max(0.0, -snapshot.j_value) * 0.5 + max(snapshot.dif_value, 0.0) * 20 + pullback_score
