"""
SuperB1Strategy - SuperB1战法
"""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register
from mytrading.strategies.super_b1_precompute import precompute_super_b1_signals
from mytrading.indicators import (
    compute_kdj,
    passes_day_constraints_today,
    zx_condition_at_positions,
)

if TYPE_CHECKING:
    from mytrading.stoploss import StopLossCondition


@register("super_b1")
class SuperB1Strategy(StrategyBase):
    """
    SuperB1 选股策略

    过滤逻辑概览：
    1. **历史匹配 (t_m)** — 在 *lookback_n* 个交易日窗口内，至少存在一日
       满足 BBIKDJStrategy
    2. **盘整区间** — 区间 [t_m, date-1] 收盘价波动率不超过 close_vol_pct
    3. **当日下跌** — (close_{date-1} - close_date) / close_{date-1} >= price_drop_pct
    4. **J 值极低** — J < j_threshold 或位于历史 j_q_threshold 分位
    """

    name = "super_b1"
    description = "SuperB1战法：盘整突破"

    def __init__(
        self,
        *,
        lookback_n: int = 60,
        close_vol_pct: float = 0.05,
        price_drop_pct: float = 0.03,
        j_threshold: float = -5,
        j_q_threshold: float = 0.10,
        B1_params: dict[str, Any] | None = None,
    ) -> None:
        self.lookback_n = lookback_n
        self.close_vol_pct = close_vol_pct
        self.price_drop_pct = price_drop_pct
        self.j_threshold = j_threshold
        self.j_q_threshold = j_q_threshold
        self.B1_params = B1_params

        super().__init__(
            lookback_n=lookback_n,
            close_vol_pct=close_vol_pct,
            price_drop_pct=price_drop_pct,
            j_threshold=j_threshold,
            j_q_threshold=j_q_threshold,
            B1_params=B1_params,
        )

        # 延迟导入避免循环依赖
        from mytrading.strategies.bbi_kdj import BBIKDJStrategy
        self.bbi_strategy = BBIKDJStrategy(**(B1_params or {}))
        self._extra_for_bbi = self.bbi_strategy.max_window + 20

    def _validate_params(self) -> None:
        if self.lookback_n < 2:
            raise ValueError("lookback_n 应 >= 2")
        if not (0 < self.close_vol_pct < 1):
            raise ValueError("close_vol_pct 应位于 (0, 1) 区间")
        if not (0 < self.price_drop_pct < 1):
            raise ValueError("price_drop_pct 应位于 (0, 1) 区间")
        if not (0 <= self.j_q_threshold <= 1):
            raise ValueError("j_q_threshold 应位于 [0, 1] 区间")
        if self.B1_params is None:
            raise ValueError("B1_params 没有给出")

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if len(hist) < 2:
            return False

        if not passes_day_constraints_today(hist):
            return False

        if len(hist) < self.lookback_n + self._extra_for_bbi:
            return False

        lb_hist = hist.tail(self.lookback_n + 1)
        date_by_index = pd.Series(
            pd.to_datetime(hist["date"], errors="coerce").dt.date.to_numpy(),
            index=hist.index,
        )
        candidate_days = [date_by_index.loc[idx] for idx in lb_hist.index[:-1]]
        bbi_signals = self.bbi_strategy.precompute_signals({"_": hist}, candidate_days) or {}
        bbi_dates = set(bbi_signals.get("_", []))

        tm_idx: int | None = None
        for idx in lb_hist.index[:-1]:
            if date_by_index.loc[idx] not in bbi_dates:
                continue
            tm_idx = idx
            stable_seg = hist.loc[tm_idx : hist.index[-2], "close"]
            if len(stable_seg) < 3:
                tm_idx = None
                break
            high, low = stable_seg.max(), stable_seg.min()
            if low <= 0 or (high / low - 1) > self.close_vol_pct:
                tm_idx = None
                continue
            break
        if tm_idx is None:
            return False

        # 在 t_m 当日检查知行条件
        tm_pos = hist.index.get_loc(tm_idx)
        if not zx_condition_at_positions(
            hist, require_close_gt_long=True, require_short_gt_long=True, pos=tm_pos
        ):
            return False

        # Step-3: 当日相对前一日跌幅
        close_today, close_prev = hist["close"].iloc[-1], hist["close"].iloc[-2]
        if close_prev <= 0 or (close_prev - close_today) / close_prev < self.price_drop_pct:
            return False

        # Step-4: J 值极低
        kdj = compute_kdj(hist)
        j_today = float(kdj["J"].iloc[-1])
        j_window = kdj["J"].iloc[-self.lookback_n :].dropna()
        j_q_val = float(j_window.quantile(self.j_q_threshold)) if not j_window.empty else np.nan
        if not (j_today < self.j_threshold or j_today <= j_q_val):
            return False

        # 当日仅要求短期线>长期线
        if not zx_condition_at_positions(
            hist, require_close_gt_long=False, require_short_gt_long=True, pos=None
        ):
            return False

        return True

    def get_stop_loss(self) -> StopLossCondition:
        """
        SuperB1 止损：价格止损 + 时间止损 + S1 + 开盘价 + MA

        Returns
        -------
        StopLossCondition
            组合止损条件
        """
        from mytrading.stoploss import (
            CompositeStopLoss,
            MAStopLoss,
            OpenPriceStopLoss,
            PriceStopLoss,
            S1StopLoss,
            TimeStopLoss,
        )

        return CompositeStopLoss([
            PriceStopLoss(buffer_pct=0.01, use_close=True),  # B1最低价-1%
            TimeStopLoss(max_days=3),  # 3天不涨
            S1StopLoss(),  # S1出货信号
            OpenPriceStopLoss(use_close=True),  # 跌破买入日开盘价
            MAStopLoss(ma_period=20, use_close=True),  # 跌破MA20
        ])

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_super_b1_signals(
            data, trading_days,
            lookback_n=self.lookback_n,
            close_vol_pct=self.close_vol_pct,
            price_drop_pct=self.price_drop_pct,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
            bbi_params=self._collect_bbi_params(),
            extra_for_bbi=self._extra_for_bbi,
        )

    def _collect_bbi_params(self) -> dict[str, Any]:
        """从内部 BBIKDJStrategy 实例提取 precompute_bbi_kdj_signals 所需参数。"""
        bs = self.bbi_strategy
        return {
            "bbi_min_window": bs.bbi_min_window,
            "max_window": bs.max_window,
            "bbi_q_threshold": bs.bbi_q_threshold,
            "j_threshold": bs.j_threshold,
            "j_q_threshold": bs.j_q_threshold,
            "price_range_pct": bs.price_range_pct,
        }

    def select(self, date_input: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        target = date_input.date() if hasattr(date_input, "date") else date_input
        signal_table = self.precompute_signals(data, [target])
        if not signal_table:
            return []
        return [code for code, dates in signal_table.items() if target in dates]
