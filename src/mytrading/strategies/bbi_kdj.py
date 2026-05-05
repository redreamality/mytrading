# ABOUTME: BBI-KDJ（少妇战法）选股策略实现。条件：BBI 导数上升 + KDJ 超卖 + DIF>0。
# 预计算逻辑已提取到 bbi_kdj_precompute.py。
"""BBIKDJStrategy - 少妇战法。"""
from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

from mytrading.factors import build_b1_setup_snapshot, score_b1_setup, summarize_b1_setup
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.base_methods import base_get_entry_context
from mytrading.strategies.bbi_kdj_precompute import (
    check_bbi_uptrend_fast,
    precompute_bbi_kdj_signals,
)
from mytrading.strategies.registry import register
from mytrading.indicators import (
    compute_bbi,
    compute_dif,
)

if TYPE_CHECKING:
    from mytrading.stoploss import PositionInfo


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
        bbi_min_window: int = 20,
        max_window: int = 60,
        price_range_pct: float = 0.5,
        bbi_q_threshold: float = 0.1,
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
        factor = build_b1_setup_snapshot(
            hist,
            bbi_min_window=self.bbi_min_window,
            max_window=self.max_window,
            price_range_pct=self.price_range_pct,
            bbi_q_threshold=self.bbi_q_threshold,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
        )
        return factor.passed

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_bbi_kdj_signals(
            data,
            trading_days,
            bbi_min_window=self.bbi_min_window,
            max_window=self.max_window,
            bbi_q_threshold=self.bbi_q_threshold,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
            price_range_pct=self.price_range_pct,
        )

    def _check_bbi_uptrend_fast(self, bbi_seg) -> bool:
        return check_bbi_uptrend_fast(
            bbi_seg,
            bbi_min_window=self.bbi_min_window,
            max_window=self.max_window,
            bbi_q_threshold=self.bbi_q_threshold,
        )

    def get_sell_signal(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str]:
        """卖出策略：跌破 BBI 且 DIF 转弱时离场"""
        if len(history) < 20:
            return False, ""

        hist = history.tail(self.max_window + 20).copy()
        hist["BBI"] = compute_bbi(hist)
        hist["DIF"] = compute_dif(hist)

        close_price = float(current_bar["close"])
        bbi_value = float(hist["BBI"].iloc[-1])
        dif_value = float(hist["DIF"].iloc[-1])

        if close_price < bbi_value and dif_value <= 0:
            return True, f"策略卖出: 跌破BBI且DIF<=0 ({close_price:.2f} < {bbi_value:.2f})"
        return False, ""

    def supports_structured_signals(self) -> bool:
        return True

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        factor = build_b1_setup_snapshot(
            hist,
            bbi_min_window=self.bbi_min_window,
            max_window=self.max_window,
            price_range_pct=self.price_range_pct,
            bbi_q_threshold=self.bbi_q_threshold,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
        )
        return summarize_b1_setup(factor)

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        factor = build_b1_setup_snapshot(
            hist,
            bbi_min_window=self.bbi_min_window,
            max_window=self.max_window,
            price_range_pct=self.price_range_pct,
            bbi_q_threshold=self.bbi_q_threshold,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
        )
        return score_b1_setup(factor)

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return ["B1_SETUP", "BBI_UPTREND", "KDJ_OVERSOLD", "DIF_POSITIVE"]

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, object]:
        factor = build_b1_setup_snapshot(
            hist,
            bbi_min_window=self.bbi_min_window,
            max_window=self.max_window,
            price_range_pct=self.price_range_pct,
            bbi_q_threshold=self.bbi_q_threshold,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
        )
        return {"b1_setup": asdict(factor)}

    def get_trade_profile(self) -> dict[str, object]:
        return {
            "universe": "A股日线股票池，由少妇战法过滤器定义。",
            "holding_profile": "偏波段持有，直到趋势破坏或风控退出。",
            "target_weight": 0.2,
            "signal_family": "B1",
        }

    def get_exit_plan(self) -> list[str]:
        return [
            "策略卖出：跌破 BBI 且 DIF<=0。",
            "初始止损：买入信号当日最低价。",
            "默认放飞：收益达到 6% 后按 3% 回撤退出。",
        ]

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = base_get_entry_context(hist)
        context.update(
            {
                "signal_family": "B1",
                "use_zhixing_lifecycle": True,
                "patience_days": 3,
                "no_rise_action": "sell",
                "fly_activate_profit": 0.06,
                "fly_pullback_pct": 0.03,
                "fly_trim_ratio": 0.5,
                "s1_volume_ratio": 2.0,
                "s1_drop_pct": 0.03,
                "drip_trim_ratio": 0.33,
                "white_line_sell_ratio": 0.5,
            }
        )
        return context
