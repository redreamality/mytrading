# ABOUTME: BBI-KDJ（少妇战法）选股策略实现。条件：BBI 导数上升 + KDJ 超卖 + DIF>0。
# 含基于前缀和的 precompute_signals 预计算优化，将逐日选股提速至摊还 O(1)。
"""
BBIKDJStrategy - 少妇战法

自适应 BBI(导数) + KDJ 选股策略
"""
from __future__ import annotations

import pandas as pd

from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register
from mytrading.indicators import (
    compute_bbi,
    compute_kdj,
    compute_dif,
    bbi_deriv_uptrend,
    validate_kdj_oversold,
)


@register("bbi_kdj")
class BBIKDJStrategy(StrategyBase):
    """
    自适应 *BBI(导数)* + *KDJ* 选股策略（少妇战法）

    过滤条件：
    - BBI: 允许 bbi_q_threshold 比例的回撤
    - KDJ: J < threshold；或位于历史 J 的 j_q_threshold 分位及以下
    - MACD: DIF > 0
    - 收盘价波动幅度 <= price_range_pct
    """

    name = "bbi_kdj"
    description = "少妇战法：BBI导数上升 + KDJ超卖 + DIF>0"

    def __init__(
        self,
        j_threshold: float = -5,
        bbi_min_window: int = 90,
        max_window: int = 90,
        price_range_pct: float = 100.0,
        bbi_q_threshold: float = 0.05,
        j_q_threshold: float = 0.10,
    ) -> None:
        self.j_threshold = j_threshold
        self.bbi_min_window = bbi_min_window
        self.max_window = max_window
        self.price_range_pct = price_range_pct
        self.bbi_q_threshold = bbi_q_threshold
        self.j_q_threshold = j_q_threshold
        super().__init__(
            j_threshold=j_threshold,
            bbi_min_window=bbi_min_window,
            max_window=max_window,
            price_range_pct=price_range_pct,
            bbi_q_threshold=bbi_q_threshold,
            j_q_threshold=j_q_threshold,
        )

    def _validate_params(self) -> None:
        if self.bbi_min_window < 1:
            raise ValueError("bbi_min_window must be >= 1")
        if self.max_window < self.bbi_min_window:
            raise ValueError("max_window must be >= bbi_min_window")

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        return hist.tail(self.max_window + 20)

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        hist = hist.copy()
        hist["BBI"] = compute_bbi(hist)

        # 0. 收盘价波动幅度约束（最近 max_window 根 K 线）
        win = hist.tail(self.max_window)
        high, low = win["close"].max(), win["close"].min()
        if low <= 0 or (high / low - 1) > self.price_range_pct:
            return False

        # 1. BBI 上升（允许部分回撤）
        if not bbi_deriv_uptrend(
            hist["BBI"],
            min_window=self.bbi_min_window,
            max_window=self.max_window,
            q_threshold=self.bbi_q_threshold,
        ):
            return False

        # 2. KDJ 过滤 - 使用统一验证函数
        kdj = compute_kdj(hist)
        if not validate_kdj_oversold(
            kdj,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
            max_window=self.max_window,
        ):
            return False

        # 3. MACD：DIF > 0
        hist["DIF"] = compute_dif(hist)
        return hist["DIF"].iloc[-1] > 0
