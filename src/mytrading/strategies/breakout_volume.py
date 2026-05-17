"""
BreakoutVolumeStrategy - TePu战法

放量突破 + KDJ + DIF>0 + 收盘价波动幅度 选股策略
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register
from mytrading.indicators import (
    compute_kdj,
    compute_dif,
    validate_kdj_oversold,
)


@register("breakout_volume")
class BreakoutVolumeStrategy(StrategyBase):
    """
    放量突破 + KDJ + DIF>0 + 收盘价波动幅度 选股策略（TePu战法）

    过滤条件：
    1. 收盘价波动幅度在阈值内
    2. KDJ 满足超卖条件且 DIF > 0
    3. 存在放量突破日
    """

    name = "breakout_volume"
    description = "TePu战法：放量突破 + KDJ超卖 + DIF>0"

    def __init__(
        self,
        j_threshold: float = 0.0,
        up_threshold: float = 3.0,
        volume_threshold: float = 2.0 / 3,
        offset: int = 15,
        max_window: int = 120,
        price_range_pct: float = 10.0,
        j_q_threshold: float = 0.10,
    ) -> None:
        self.j_threshold = j_threshold
        self.up_threshold = up_threshold
        self.volume_threshold = volume_threshold
        self.offset = offset
        self.max_window = max_window
        self.price_range_pct = price_range_pct
        self.j_q_threshold = j_q_threshold
        super().__init__(
            j_threshold=j_threshold,
            up_threshold=up_threshold,
            volume_threshold=volume_threshold,
            offset=offset,
            max_window=max_window,
            price_range_pct=price_range_pct,
            j_q_threshold=j_q_threshold,
        )

    def _validate_params(self) -> None:
        if self.offset < 1:
            raise ValueError("offset must be >= 1")

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if len(hist) < self.offset + 2:
            return False

        hist = hist.tail(self.max_window).copy()

        # ---- 收盘价波动幅度约束 ----
        high, low = hist["close"].max(), hist["close"].min()
        if low <= 0 or (high / low - 1) > self.price_range_pct:
            return False

        # ---- 技术指标 ----
        hist = compute_kdj(hist)
        hist["pct_chg"] = hist["close"].pct_change() * 100
        hist["DIF"] = compute_dif(hist)

        # 0) 指定日约束：J < j_threshold 或位于历史分位；且 DIF > 0
        if not validate_kdj_oversold(
            hist,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
            max_window=self.max_window,
        ):
            return False
        if hist["DIF"].iloc[-1] <= 0:
            return False

        # ---- 放量突破条件 ----
        n = len(hist)
        wnd_start = max(0, n - self.offset - 1)
        last_idx = n - 1

        for t_idx in range(wnd_start, last_idx):  # 探索突破日 T
            row = hist.iloc[t_idx]

            # 1) 单日涨幅
            if row["pct_chg"] < self.up_threshold:
                continue

            # 2) 相对放量
            vol_T = row["volume"]
            if vol_T <= 0:
                continue
            vols_except_T = hist["volume"].drop(index=hist.index[t_idx])
            if not (vols_except_T <= self.volume_threshold * vol_T).all():
                continue

            # 3) 创新高
            if row["close"] <= hist["close"].iloc[:t_idx].max():
                continue

            # 4) T 之后 J 值维持高位
            if not (hist["J"].iloc[t_idx:last_idx] > hist["J"].iloc[-1] - 10).all():
                continue

            return True  # 满足所有条件

        return False

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        if not trading_days:
            return {}
        day_set = set(trading_days)
        signals: dict[str, list[date]] = {}
        for code, df in data.items():
            ordered = df.sort_values("date").reset_index(drop=True)
            dates = pd.to_datetime(ordered["date"]).dt.date
            hits = []
            for idx, day in enumerate(dates):
                if day not in day_set:
                    continue
                hist = ordered.iloc[: idx + 1].tail(self.max_window)
                if self._passes_filters(hist):
                    hits.append(day)
            if hits:
                signals[code] = hits
        return signals

    def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        # 复用 base_select 的日期类型兼容逻辑，避免 datetime64 vs date 比较错误
        from mytrading.strategies.base_methods import base_select
        return base_select(self, date, data)
