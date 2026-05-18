"""
PeakKDJStrategy - 填坑战法

Peaks + KDJ 选股策略
"""
from __future__ import annotations

from dataclasses import asdict

import pandas as pd

from mytrading.factors import (
    build_fill_pit_retest_snapshot,
    score_fill_pit_retest,
    summarize_fill_pit_retest,
)
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register


@register("peak_kdj")
class PeakKDJStrategy(StrategyBase):
    """
    Peaks + KDJ 选股策略（填坑战法）

    过滤条件：
    1. 检测历史峰值
    2. 当日收盘价与目标峰值波动率在阈值内
    3. KDJ 满足超卖条件
    """

    name = "peak_kdj"
    description = "填坑战法：峰值检测 + 价格回归 + KDJ超卖"

    def __init__(
        self,
        j_threshold: float = -5,
        max_window: int = 90,
        fluc_threshold: float = 0.03,
        gap_threshold: float = 0.02,
        j_q_threshold: float = 0.10,
    ) -> None:
        self.j_threshold = j_threshold
        self.max_window = max_window
        self.fluc_threshold = fluc_threshold  # 当日↔peak_(t-n) 波动率上限
        self.gap_threshold = gap_threshold  # oc_prev 必须高于区间最低收盘价的比例
        self.j_q_threshold = j_q_threshold
        super().__init__(
            j_threshold=j_threshold,
            max_window=max_window,
            fluc_threshold=fluc_threshold,
            gap_threshold=gap_threshold,
            j_q_threshold=j_q_threshold,
        )

    def _validate_params(self) -> None:
        if self.max_window < 10:
            raise ValueError("max_window must be >= 10")

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        return hist.tail(self.max_window + 20)

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return self._build_factor(hist).passed

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        return summarize_fill_pit_retest(self._build_factor(hist))

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        return score_fill_pit_retest(self._build_factor(hist), fluc_threshold=self.fluc_threshold)

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return ["FILL_PIT_RETEST"] if self._build_factor(hist).passed else []

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, object]:
        return {"fill_pit_retest": asdict(self._build_factor(hist))}

    def _build_factor(self, hist: pd.DataFrame):
        return build_fill_pit_retest_snapshot(
            hist,
            j_threshold=self.j_threshold,
            max_window=self.max_window,
            fluc_threshold=self.fluc_threshold,
            gap_threshold=self.gap_threshold,
            j_q_threshold=self.j_q_threshold,
        )
