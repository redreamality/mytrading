from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators import compute_kdj, find_peaks_in_df, validate_kdj_oversold


@dataclass(frozen=True)
class FillPitRetestSnapshot:
    passed: bool
    close_price: float
    target_peak_close: float
    target_peak_oc_max: float
    target_peak_date: str
    latest_peak_oc_max: float
    latest_peak_date: str
    pit_low_close: float
    pit_depth_pct: float
    target_distance_pct: float
    j_value: float
    j_quantile: float
    structure_ok: bool
    price_near_target: bool
    kdj_ok: bool


def build_fill_pit_retest_snapshot(
    hist: pd.DataFrame,
    *,
    j_threshold: float = -5,
    max_window: int = 90,
    fluc_threshold: float = 0.03,
    gap_threshold: float = 0.02,
    j_q_threshold: float = 0.10,
) -> FillPitRetestSnapshot:
    required = {"date", "open", "high", "low", "close"}
    if hist.empty or not required.issubset(hist.columns):
        return _empty_snapshot()

    ordered = hist.tail(max_window + 20).copy().sort_values("date").reset_index(drop=True)
    close_price = float(ordered["close"].iloc[-1])
    ordered["date"] = pd.to_datetime(ordered["date"], errors="coerce")
    ordered["oc_max"] = ordered[["open", "close"]].max(axis=1)

    peaks = find_peaks_in_df(ordered, column="oc_max", distance=6, prominence=0.5)
    today = ordered.iloc[-1]["date"]
    peaks = peaks[peaks["date"] < today].reset_index(drop=True)
    if len(peaks) < 2:
        return _empty_snapshot(close_price)

    latest_peak = peaks.iloc[-1]
    target = _find_target_peak(ordered, peaks, latest_peak, gap_threshold)
    if target is None:
        return _empty_snapshot(close_price)

    target_peak, pit_low_close = target
    target_close = float(target_peak["close"])
    target_distance = _distance(close_price, target_close)
    price_near = np.isfinite(target_distance) and abs(target_distance) <= fluc_threshold

    kdj = compute_kdj(ordered)
    j_value, j_quantile = _kdj_stats(kdj, max_window, j_q_threshold)
    kdj_ok = validate_kdj_oversold(kdj, j_threshold, j_q_threshold, max_window)
    pit_depth = _distance(float(target_peak["oc_max"]), pit_low_close)
    passed = price_near and kdj_ok

    return FillPitRetestSnapshot(
        passed=bool(passed),
        close_price=close_price,
        target_peak_close=target_close,
        target_peak_oc_max=float(target_peak["oc_max"]),
        target_peak_date=str(pd.Timestamp(target_peak["date"]).date()),
        latest_peak_oc_max=float(latest_peak["oc_max"]),
        latest_peak_date=str(pd.Timestamp(latest_peak["date"]).date()),
        pit_low_close=pit_low_close,
        pit_depth_pct=pit_depth,
        target_distance_pct=target_distance,
        j_value=j_value,
        j_quantile=j_quantile,
        structure_ok=True,
        price_near_target=bool(price_near),
        kdj_ok=bool(kdj_ok),
    )


def score_fill_pit_retest(snapshot: FillPitRetestSnapshot, *, fluc_threshold: float = 0.03) -> float:
    if not snapshot.passed:
        return 0.0
    threshold = fluc_threshold if fluc_threshold > 0 else 0.03
    near_score = max(0.0, 1.0 - abs(snapshot.target_distance_pct) / threshold) * 20.0
    pit_score = min(max(snapshot.pit_depth_pct, 0.0) * 100.0, 20.0)
    j_score = min(max(-snapshot.j_value, 0.0), 20.0)
    return near_score + pit_score + j_score


def score_fill_pit_retest_signal(hist: pd.DataFrame) -> float:
    return score_fill_pit_retest(build_fill_pit_retest_snapshot(hist))


def summarize_fill_pit_retest(snapshot: FillPitRetestSnapshot) -> list[str]:
    return [
        f"填坑回踩：当前价 {snapshot.close_price:.2f} 距旧峰收盘 {snapshot.target_peak_close:.2f} 为 {snapshot.target_distance_pct:.2%}。",
        f"旧峰 {snapshot.target_peak_date}，最新峰 {snapshot.latest_peak_date}，坑底回撤 {snapshot.pit_depth_pct:.2%}。",
        f"KDJ J 值 {snapshot.j_value:.2f}，历史低分位参考 {snapshot.j_quantile:.2f}。",
    ]


def _find_target_peak(
    ordered: pd.DataFrame,
    peaks: pd.DataFrame,
    latest_peak: pd.Series,
    gap_threshold: float,
) -> tuple[pd.Series, float] | None:
    total = len(peaks)
    for idx in range(total - 2, -1, -1):
        peak = peaks.iloc[idx]
        if float(latest_peak["oc_max"]) <= float(peak["oc_max"]):
            continue
        if idx < total - 2 and not (peaks.iloc[idx + 1 : total - 1]["oc_max"] < peak["oc_max"]).all():
            continue
        pit_low = _pit_low_close(ordered, peak["date"], latest_peak["date"])
        if not np.isfinite(pit_low):
            continue
        if float(peak["oc_max"]) <= pit_low * (1 + gap_threshold):
            continue
        return peak, pit_low
    return None


def _pit_low_close(ordered: pd.DataFrame, start_date, end_date) -> float:
    between = ordered[(ordered["date"] > start_date) & (ordered["date"] < end_date)]
    return float(between["close"].min()) if not between.empty else float("nan")


def _kdj_stats(kdj: pd.DataFrame, max_window: int, j_q_threshold: float) -> tuple[float, float]:
    if "J" not in kdj.columns or kdj.empty:
        return float("nan"), float("nan")
    j_value = float(kdj.iloc[-1]["J"])
    j_window = kdj["J"].tail(max_window).dropna()
    if j_window.empty:
        return j_value, float("nan")
    return j_value, float(j_window.quantile(j_q_threshold))


def _distance(price: float, anchor: float) -> float:
    return price / anchor - 1.0 if anchor > 0 else float("nan")


def _empty_snapshot(close_price: float = float("nan")) -> FillPitRetestSnapshot:
    nan = float("nan")
    return FillPitRetestSnapshot(False, close_price, nan, nan, "", nan, "", nan, nan, nan, nan, nan, False, False, False)
