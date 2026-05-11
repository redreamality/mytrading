"""
BigBullishStrategy - 暴力K战法
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import date
import pandas as pd

from mytrading.factors import build_bullish_breakout_snapshot
from mytrading.factors.violent_kline import score_violent_kline_retest_signal
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.base_methods import base_get_entry_context
from mytrading.strategies.big_bullish_precompute import precompute_big_bullish_signals
from mytrading.strategies.registry import register


@register("big_bullish")
class BigBullishStrategy(StrategyBase):
    """
    暴力K战法选股策略

    过滤条件：
    1) 长阳：当日涨幅 > up_pct_threshold
    2) 上影线比例 < upper_wick_pct_max
    3) 放量：当日成交量 > 前 n 日均量 * vol_multiple
    4) 收盘价 < ZXDQ * close_lt_zxdq_mult（偏离短线小于阈值）
    """

    name = "big_bullish"
    description = "暴力K战法：长阳 + 放量 + 知行线"

    def __init__(
        self,
        *,
        up_pct_threshold: float = 0.04,
        upper_wick_pct_max: float = 0.5,
        vol_lookback_n: int = 20,
        vol_multiple: float = 1.5,
        min_history: int | None = None,
        require_bullish_close: bool = True,
        ignore_zero_volume: bool = True,
        close_lt_zxdq_mult: float = 1.0,
    ) -> None:
        self.up_pct_threshold = float(up_pct_threshold)
        self.upper_wick_pct_max = float(upper_wick_pct_max)
        self.vol_lookback_n = int(vol_lookback_n)
        self.vol_multiple = float(vol_multiple)
        self.require_bullish_close = bool(require_bullish_close)
        self.ignore_zero_volume = bool(ignore_zero_volume)
        self.close_lt_zxdq_mult = float(close_lt_zxdq_mult)
        self.min_history = int(min_history) if min_history is not None else (self.vol_lookback_n + 2)
        super().__init__(
            up_pct_threshold=up_pct_threshold,
            upper_wick_pct_max=upper_wick_pct_max,
            vol_lookback_n=vol_lookback_n,
            vol_multiple=vol_multiple,
            min_history=min_history,
            require_bullish_close=require_bullish_close,
            ignore_zero_volume=ignore_zero_volume,
            close_lt_zxdq_mult=close_lt_zxdq_mult,
        )

    def _validate_params(self) -> None:
        if self.up_pct_threshold <= 0:
            raise ValueError("up_pct_threshold 应 > 0")
        if self.upper_wick_pct_max < 0:
            raise ValueError("upper_wick_pct_max 应 >= 0")
        if self.vol_lookback_n < 1:
            raise ValueError("vol_lookback_n 应 >= 1")
        if self.vol_multiple <= 0:
            raise ValueError("vol_multiple 应 > 0")
        if self.close_lt_zxdq_mult <= 0:
            raise ValueError("close_lt_zxdq_mult 应 > 0")

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if hist is None or hist.empty or len(hist) < self.min_history:
            return False
        factor = build_bullish_breakout_snapshot(
            hist,
            up_pct_threshold=self.up_pct_threshold,
            upper_wick_pct_max=self.upper_wick_pct_max,
            vol_lookback_n=self.vol_lookback_n,
            vol_multiple=self.vol_multiple,
            require_bullish_close=self.require_bullish_close,
            ignore_zero_volume=self.ignore_zero_volume,
            close_lt_zxdq_mult=self.close_lt_zxdq_mult,
        )
        return factor.passed

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_big_bullish_signals(
            data,
            trading_days,
            up_pct_threshold=self.up_pct_threshold,
            upper_wick_pct_max=self.upper_wick_pct_max,
            vol_lookback_n=self.vol_lookback_n,
            vol_multiple=self.vol_multiple,
            min_history=self.min_history,
            require_bullish_close=self.require_bullish_close,
            ignore_zero_volume=self.ignore_zero_volume,
            close_lt_zxdq_mult=self.close_lt_zxdq_mult,
        )

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return ["B2_CONFIRMATION", "LONG_BULLISH_BAR", "VOLUME_CONFIRM", "ZXDQ_NEARBY"]

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, object]:
        factor = build_bullish_breakout_snapshot(
            hist,
            up_pct_threshold=self.up_pct_threshold,
            upper_wick_pct_max=self.upper_wick_pct_max,
            vol_lookback_n=self.vol_lookback_n,
            vol_multiple=self.vol_multiple,
            require_bullish_close=self.require_bullish_close,
            ignore_zero_volume=self.ignore_zero_volume,
            close_lt_zxdq_mult=self.close_lt_zxdq_mult,
        )
        return {"bullish_breakout": asdict(factor)}

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        return score_violent_kline_retest_signal(hist)

    def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        # 复用 base_select 的日期类型兼容逻辑，避免 datetime64 vs date 比较错误
        from mytrading.strategies.base_methods import base_select
        return base_select(self, date, data)

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        need_len = max(self.min_history, self.vol_lookback_n + 2)
        return hist.tail(need_len)

    def get_trade_profile(self) -> dict[str, object]:
        return {
            "universe": "A股日线股票池，由长阳确认与知行线条件过滤。",
            "holding_profile": "偏爆发确认，没涨优先减仓。",
            "target_weight": 0.2,
            "signal_family": "B2",
        }

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = base_get_entry_context(hist)
        context.update(
            {
                "signal_family": "B2",
                "use_zhixing_lifecycle": True,
                "patience_days": 2,
                "no_rise_action": "trim",
                "no_rise_trim_ratio": 0.5,
                "fly_activate_profit": 0.05,
                "fly_pullback_pct": 0.03,
                "fly_trim_ratio": 0.5,
                "s1_volume_ratio": 2.0,
                "s1_drop_pct": 0.03,
                "drip_trim_ratio": 0.33,
                "white_line_sell_ratio": 0.5,
            }
        )
        return context
