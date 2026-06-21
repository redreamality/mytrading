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
from mytrading.strategies.big_bullish_entry import (
    entry_confirmation_passes,
    entry_signal_history,
)
from mytrading.strategies.big_bullish_params import (
    factor_kwargs,
    precompute_kwargs,
    resolve_big_bullish_params,
)
from mytrading.strategies.big_bullish_precompute import precompute_big_bullish_signals
from mytrading.strategies.big_bullish_profile import (
    big_bullish_entry_context,
    big_bullish_trade_profile,
)
from mytrading.strategies.registry import register


@register("big_bullish")
class BigBullishStrategy(StrategyBase):
    name = "big_bullish"
    description = "暴力K战法：底部长阳 + 放量 + B1/B2质量过滤"

    def __init__(
        self,
        *,
        quality_profile: str = "audit",
        up_pct_threshold: float | None = None,
        upper_wick_pct_max: float | None = None,
        vol_lookback_n: int = 20,
        vol_multiple: float | None = None,
        vol_multiple_max: float | None = None,
        min_history: int | None = None,
        require_bullish_close: bool = True,
        ignore_zero_volume: bool = True,
        close_lt_zxdq_mult: float | None = None,
        line_source: str | None = None,
        max_kdj_j: float | None = None,
        prev_j_max: float | None = None,
        prev_j_lookback: int = 10,
        require_j_turn_up: bool | None = None,
        require_zhixing_right_side: bool | None = None,
        price_position_lookback: int = 120,
        max_price_position: float | None = None,
        entry_confirm_days: int = 0,
        entry_low_buffer: float = 0.98,
        entry_volume_max_ratio: float | None = None,
        entry_require_reclaim_close: bool = False,
    ) -> None:
        params = resolve_big_bullish_params(
            quality_profile=quality_profile,
            up_pct_threshold=up_pct_threshold,
            upper_wick_pct_max=upper_wick_pct_max,
            vol_lookback_n=vol_lookback_n,
            vol_multiple=vol_multiple,
            vol_multiple_max=vol_multiple_max,
            min_history=min_history,
            require_bullish_close=require_bullish_close,
            ignore_zero_volume=ignore_zero_volume,
            close_lt_zxdq_mult=close_lt_zxdq_mult,
            line_source=line_source,
            max_kdj_j=max_kdj_j,
            prev_j_max=prev_j_max,
            prev_j_lookback=prev_j_lookback,
            require_j_turn_up=require_j_turn_up,
            require_zhixing_right_side=require_zhixing_right_side,
            price_position_lookback=price_position_lookback,
            max_price_position=max_price_position,
            entry_confirm_days=entry_confirm_days,
            entry_low_buffer=entry_low_buffer,
            entry_volume_max_ratio=entry_volume_max_ratio,
            entry_require_reclaim_close=entry_require_reclaim_close,
        )
        self._big_bullish_params = params
        for key, value in vars(params).items():
            setattr(self, key, value)
        super().__init__(**vars(params))

    def _validate_params(self) -> None:
        if self.up_pct_threshold <= 0:
            raise ValueError("up_pct_threshold 应 > 0")
        if self.upper_wick_pct_max < 0:
            raise ValueError("upper_wick_pct_max 应 >= 0")
        if self.vol_lookback_n < 1:
            raise ValueError("vol_lookback_n 应 >= 1")
        if self.vol_multiple <= 0:
            raise ValueError("vol_multiple 应 > 0")
        if self.vol_multiple_max is not None and self.vol_multiple_max < self.vol_multiple:
            raise ValueError("vol_multiple_max 应 >= vol_multiple")
        if self.close_lt_zxdq_mult <= 0:
            raise ValueError("close_lt_zxdq_mult 应 > 0")
        if self.line_source not in {"zxdq", "bbi"}:
            raise ValueError("line_source 应为 zxdq 或 bbi")
        if self.prev_j_lookback < 1:
            raise ValueError("prev_j_lookback 应 >= 1")
        if self.price_position_lookback < 2:
            raise ValueError("price_position_lookback 应 >= 2")
        if self.entry_confirm_days < 0:
            raise ValueError("entry_confirm_days 应 >= 0")
        if self.entry_low_buffer <= 0:
            raise ValueError("entry_low_buffer 应 > 0")
        if self.entry_volume_max_ratio is not None and self.entry_volume_max_ratio <= 0:
            raise ValueError("entry_volume_max_ratio 应 > 0")

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if hist is None or hist.empty:
            return False
        signal_hist = entry_signal_history(hist, self.entry_confirm_days)
        if len(signal_hist) < self.min_history:
            return False
        factor = build_bullish_breakout_snapshot(
            signal_hist,
            up_pct_threshold=self.up_pct_threshold,
            upper_wick_pct_max=self.upper_wick_pct_max,
            vol_lookback_n=self.vol_lookback_n,
            vol_multiple=self.vol_multiple,
            require_bullish_close=self.require_bullish_close,
            ignore_zero_volume=self.ignore_zero_volume,
            **factor_kwargs(self._big_bullish_params),
        )
        return factor.passed and entry_confirmation_passes(
            hist,
            self.entry_confirm_days,
            low_buffer=self.entry_low_buffer,
            volume_max_ratio=self.entry_volume_max_ratio,
            require_reclaim_close=self.entry_require_reclaim_close,
        )

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_big_bullish_signals(
            data,
            trading_days,
            **precompute_kwargs(self._big_bullish_params),
        )

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        hits = ["B2_CONFIRMATION", "LONG_BULLISH_BAR", "VOLUME_CONFIRM", "WHITE_LINE_NEARBY"]
        if self.prev_j_max is not None:
            hits.append("B1_KDJ_PRECONDITION")
        if self.require_zhixing_right_side:
            hits.append("ZHIXING_RIGHT_SIDE")
        if self.max_price_position is not None:
            hits.append("LOW_OR_MID_POSITION")
        if self.entry_confirm_days:
            hits.append("ENTRY_HOLD_LOW_CONFIRMATION")
        return hits

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, object]:
        signal_hist = entry_signal_history(hist, self.entry_confirm_days)
        factor = build_bullish_breakout_snapshot(
            signal_hist,
            up_pct_threshold=self.up_pct_threshold,
            upper_wick_pct_max=self.upper_wick_pct_max,
            vol_lookback_n=self.vol_lookback_n,
            vol_multiple=self.vol_multiple,
            require_bullish_close=self.require_bullish_close,
            ignore_zero_volume=self.ignore_zero_volume,
            **factor_kwargs(self._big_bullish_params),
        )
        return {"bullish_breakout": asdict(factor)}

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        return score_violent_kline_retest_signal(hist)

    def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        # 复用 base_select 的日期类型兼容逻辑，避免 datetime64 vs date 比较错误
        from mytrading.strategies.base_methods import base_select
        return base_select(self, date, data)

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        need_len = max(self.min_history, self.vol_lookback_n + 2) + self.entry_confirm_days
        return hist.tail(need_len)

    def get_trade_profile(self) -> dict[str, object]:
        return big_bullish_trade_profile(self.entry_confirm_days)

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        return big_bullish_entry_context(hist, self.entry_confirm_days)
