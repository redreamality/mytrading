"""
B2 平行重炮形态因子。

形态: 两根放量长阳线（"一门"、"二门"）之间夹缩量调整（哑铃状），
今日为"二门"信号。区别于 zhixing_b2 的"单 K 线确认"，本因子要求左侧
也存在一根放量长阳，量化形态而非单点强度。
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mytrading.indicators.zx_lines import compute_zx_lines


@dataclass(frozen=True)
class B2ParallelSnapshot:
    passed: bool
    today_pct_change: float
    today_volume_ratio: float
    first_bull_offset: int          # 与今日的相对位移：-3 表示三天前
    first_bull_pct_change: float
    first_bull_volume_ratio: float
    consolidation_max_vol_ratio: float
    center_shift_pct: float          # close_today / close_first_bull - 1
    white_above_yellow: bool


def build_b2_parallel_snapshot(
    hist: pd.DataFrame,
    *,
    min_bull_pct: float = 0.04,
    bull_volume_ratio: float = 1.5,
    volume_lookback: int = 5,
    gap_min: int = 2,
    gap_max: int = 8,
    consolidation_max_vol_ratio: float = 0.85,
    parallel_tolerance: float = 0.03,
    max_upper_wick_pct: float = 0.02,
    require_zx_uptrend: bool = True,
) -> B2ParallelSnapshot:
    min_required = max(gap_max + 2, volume_lookback + 2)
    if hist.empty or len(hist) < min_required:
        return _empty_snapshot()

    ordered = hist.sort_values("date").reset_index(drop=True)
    today_idx = len(ordered) - 1
    today_pct, today_vol_ratio = _bull_bar_stats(ordered, today_idx, volume_lookback)

    if not _is_qualifying_bull(
        ordered, today_idx, today_pct, today_vol_ratio,
        min_bull_pct, bull_volume_ratio, max_upper_wick_pct,
    ):
        return _empty_snapshot(today_pct=today_pct, today_vol_ratio=today_vol_ratio)

    first_bull_idx = _find_first_bull(
        ordered, today_idx, gap_min, gap_max, volume_lookback,
        min_bull_pct, bull_volume_ratio, max_upper_wick_pct,
    )
    if first_bull_idx is None:
        return _empty_snapshot(today_pct=today_pct, today_vol_ratio=today_vol_ratio)

    fb_pct, fb_vol_ratio = _bull_bar_stats(ordered, first_bull_idx, volume_lookback)
    cons_vol_ratio = _consolidation_vol_ratio(ordered, first_bull_idx, today_idx)
    fb_close = float(ordered.iloc[first_bull_idx]["close"])
    today_close = float(ordered.iloc[today_idx]["close"])
    center_shift = today_close / fb_close - 1.0 if fb_close > 0 else float("nan")
    white_above_yellow = _zx_uptrend(ordered)

    cons_ok = cons_vol_ratio <= consolidation_max_vol_ratio
    parallel_ok = np.isfinite(center_shift) and center_shift >= -parallel_tolerance
    zx_ok = white_above_yellow if require_zx_uptrend else True
    passed = cons_ok and parallel_ok and zx_ok

    return B2ParallelSnapshot(
        passed=passed,
        today_pct_change=today_pct,
        today_volume_ratio=today_vol_ratio,
        first_bull_offset=first_bull_idx - today_idx,
        first_bull_pct_change=fb_pct,
        first_bull_volume_ratio=fb_vol_ratio,
        consolidation_max_vol_ratio=cons_vol_ratio,
        center_shift_pct=center_shift,
        white_above_yellow=white_above_yellow,
    )


def _bull_bar_stats(
    ordered: pd.DataFrame, idx: int, volume_lookback: int,
) -> tuple[float, float]:
    """返回 (涨幅, 量比)，量比相对于前 N 日平均成交量。"""
    if idx < 1:
        return float("nan"), float("nan")
    bar = ordered.iloc[idx]
    prev_close = float(ordered.iloc[idx - 1]["close"])
    pct_change = (
        float(bar["close"]) / prev_close - 1.0 if prev_close > 0 else float("nan")
    )
    start = max(0, idx - volume_lookback)
    avg_vol = float(ordered.iloc[start:idx]["volume"].mean())
    vol_ratio = float(bar["volume"]) / avg_vol if avg_vol > 0 else float("nan")
    return pct_change, vol_ratio


def _is_qualifying_bull(
    ordered: pd.DataFrame, idx: int,
    pct_change: float, vol_ratio: float,
    min_bull_pct: float, bull_volume_ratio: float, max_upper_wick_pct: float,
) -> bool:
    bar = ordered.iloc[idx]
    open_p = float(bar["open"])
    close_p = float(bar["close"])
    high_p = float(bar["high"])
    if close_p <= open_p:
        return False
    if not (np.isfinite(pct_change) and pct_change >= min_bull_pct):
        return False
    if not (np.isfinite(vol_ratio) and vol_ratio >= bull_volume_ratio):
        return False
    body_top = max(open_p, close_p)
    upper_wick_pct = (high_p - body_top) / body_top if body_top > 0 else float("inf")
    return upper_wick_pct <= max_upper_wick_pct


def _find_first_bull(
    ordered: pd.DataFrame, today_idx: int,
    gap_min: int, gap_max: int, volume_lookback: int,
    min_bull_pct: float, bull_volume_ratio: float, max_upper_wick_pct: float,
) -> int | None:
    """在 [today - gap_max, today - gap_min] 中找最近的合格阳线。"""
    earliest = max(0, today_idx - gap_max)
    latest = today_idx - gap_min
    for idx in range(latest, earliest - 1, -1):
        pct, vr = _bull_bar_stats(ordered, idx, volume_lookback)
        if _is_qualifying_bull(
            ordered, idx, pct, vr,
            min_bull_pct, bull_volume_ratio, max_upper_wick_pct,
        ):
            return idx
    return None


def _consolidation_vol_ratio(
    ordered: pd.DataFrame, first_bull_idx: int, today_idx: int,
) -> float:
    """中间调整期 max(volume) / volume[first_bull]，越小代表调整越缩量。"""
    fb_volume = float(ordered.iloc[first_bull_idx]["volume"])
    if fb_volume <= 0:
        return float("inf")
    middle = ordered.iloc[first_bull_idx + 1:today_idx]
    if middle.empty:
        return 0.0
    return float(middle["volume"].max()) / fb_volume


def _zx_uptrend(ordered: pd.DataFrame) -> bool:
    zxdq, zxdkx = compute_zx_lines(ordered)
    if not len(zxdq) or not len(zxdkx):
        return False
    white = float(zxdq.iloc[-1])
    yellow = float(zxdkx.iloc[-1])
    if not np.isfinite(white) or not np.isfinite(yellow):
        return False
    return white > yellow


def _empty_snapshot(
    today_pct: float = float("nan"),
    today_vol_ratio: float = float("nan"),
) -> B2ParallelSnapshot:
    return B2ParallelSnapshot(
        passed=False,
        today_pct_change=today_pct,
        today_volume_ratio=today_vol_ratio,
        first_bull_offset=0,
        first_bull_pct_change=float("nan"),
        first_bull_volume_ratio=float("nan"),
        consolidation_max_vol_ratio=float("nan"),
        center_shift_pct=float("nan"),
        white_above_yellow=False,
    )
