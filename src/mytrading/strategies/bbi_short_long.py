"""
BBIShortLongStrategy - 补票战法

BBI 上升 + 短/长期 RSV 条件 + DIF > 0 选股策略
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register
from mytrading.indicators import (
    compute_bbi,
    compute_dif,
    compute_rsv,
    bbi_deriv_uptrend,
)
from mytrading.stoploss import (
    CompositeStopLoss,
    MAStopLoss,
    OpenPriceStopLoss,
    PriceStopLoss,
    S1StopLoss,
    StopLossCondition,
    TimeStopLoss,
)


@register("bbi_short_long")
class BBIShortLongStrategy(StrategyBase):
    """
    BBI 上升 + 短/长期 RSV 条件 + DIF > 0 选股策略（补票战法）

    过滤条件：
    1. BBI 上升趋势
    2. 短/长期 RSV 满足特定条件
    3. MACD DIF > 0
    """

    name = "bbi_short_long"
    description = "补票战法：BBI上升 + 短/长期RSV条件 + DIF>0"

    def __init__(
        self,
        n_short: int = 3,
        n_long: int = 21,
        m: int = 3,
        bbi_min_window: int = 20,
        max_window: int = 60,
        bbi_q_threshold: float = 0.1,
        # RSV 条件参数
        rsv_long_start_end_threshold: float = 90.0,  # 长期RSV收尾阈值
        rsv_short_start_end_threshold: float = 90.0,  # 短期RSV首尾阈值
        rsv_short_low_threshold: float = 25.0,  # 短期RSV低点阈值
        rsv_long_min_threshold: float = 70.0,  # 长期RSV最低点阈值
    ) -> None:
        self.n_short = n_short
        self.n_long = n_long
        self.m = m
        self.bbi_min_window = bbi_min_window
        self.max_window = max_window
        self.bbi_q_threshold = bbi_q_threshold
        self.rsv_long_start_end_threshold = rsv_long_start_end_threshold
        self.rsv_short_start_end_threshold = rsv_short_start_end_threshold
        self.rsv_short_low_threshold = rsv_short_low_threshold
        self.rsv_long_min_threshold = rsv_long_min_threshold
        super().__init__(
            n_short=n_short,
            n_long=n_long,
            m=m,
            bbi_min_window=bbi_min_window,
            max_window=max_window,
            bbi_q_threshold=bbi_q_threshold,
            rsv_long_start_end_threshold=rsv_long_start_end_threshold,
            rsv_short_start_end_threshold=rsv_short_start_end_threshold,
            rsv_short_low_threshold=rsv_short_low_threshold,
            rsv_long_min_threshold=rsv_long_min_threshold,
        )

    def _validate_params(self) -> None:
        if self.m < 2:
            raise ValueError("m 必须 >= 2")

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        hist = hist.copy()
        hist["BBI"] = compute_bbi(hist)

        # 1. BBI 上升（允许部分回撤）
        if not bbi_deriv_uptrend(
            hist["BBI"],
            min_window=self.bbi_min_window,
            max_window=self.max_window,
            q_threshold=self.bbi_q_threshold,
        ):
            return False

        # 2. 计算短/长期 RSV
        hist["RSV_short"] = compute_rsv(hist, self.n_short)
        hist["RSV_long"] = compute_rsv(hist, self.n_long)

        if len(hist) < self.m:
            return False  # 数据不足

        win = hist.iloc[-self.m :]  # 最近 m 天

        # 1. 长期RSV 收尾都 >= 90
        long_series = win["RSV_long"]
        long_start_end_ok = (
            long_series.iloc[0] >= self.rsv_long_start_end_threshold
            and long_series.iloc[-1] >= self.rsv_long_start_end_threshold
        )

        # 2. 短期RSV首尾都 >= 90
        short_series = win["RSV_short"]
        short_start_end_ok = (
            short_series.iloc[0] >= self.rsv_short_start_end_threshold
            and short_series.iloc[-1] >= self.rsv_short_start_end_threshold
        )

        # 3. 短期RSV期间有过 < 25
        short_has_below_threshold = (short_series < self.rsv_short_low_threshold).any()

        # 4. 长期RSV最低点不低于70
        long_min_ok = long_series.min() >= self.rsv_long_min_threshold

        if not (
            long_start_end_ok
            and short_start_end_ok
            and short_has_below_threshold
            and long_min_ok
        ):
            return False

        # 3. MACD：DIF > 0
        hist["DIF"] = compute_dif(hist)
        return hist["DIF"].iloc[-1] > 0

    def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        # 复用 base_select 的日期类型兼容逻辑，避免 datetime64 vs date 比较错误
        from mytrading.strategies.base_methods import base_select
        return base_select(self, date, data)

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        from mytrading.strategies.bbi_short_long_precompute import (
            precompute_bbi_short_long_signals,
        )

        return precompute_bbi_short_long_signals(
            data, trading_days,
            n_short=self.n_short, n_long=self.n_long, m=self.m,
            bbi_min_window=self.bbi_min_window, max_window=self.max_window,
            bbi_q_threshold=self.bbi_q_threshold,
            rsv_long_start_end_threshold=self.rsv_long_start_end_threshold,
            rsv_short_start_end_threshold=self.rsv_short_start_end_threshold,
            rsv_short_low_threshold=self.rsv_short_low_threshold,
            rsv_long_min_threshold=self.rsv_long_min_threshold,
        )

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        # 预留足够长度：RSV 计算窗口 + BBI 检测窗口 + m
        need_len = max(self.n_short, self.n_long) + self.bbi_min_window + self.m
        return hist.tail(max(need_len, self.max_window))

    def get_stop_loss(self) -> StopLossCondition:
        # 把 TimeStopLoss.max_days 从默认 3 放宽到 5：补票战法依赖 V 字回踩后的反弹，
        # 3 天兜底过紧会把"还在补票形态中"的持仓提前割掉。
        return CompositeStopLoss([
            PriceStopLoss(buffer_pct=0.01, use_close=True),
            TimeStopLoss(max_days=5, min_profit=0.0),
            S1StopLoss(volume_ratio=2.0, drop_pct=0.03),
            OpenPriceStopLoss(use_close=True),
            MAStopLoss(ma_period=20, use_close=True),
        ])
