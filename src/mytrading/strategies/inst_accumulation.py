"""InstAccumulationStrategy - 中小机构建仓法（最小可用版）"""
from __future__ import annotations
from typing import Any
import pandas as pd

from mytrading.stoploss import (
    CompositeStopLoss,
    OpenPriceStopLoss,
    PositionInfo,
    PriceStopLoss,
    TimeStopLoss,
)
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.inst_filters import daily_b1_trigger, weekly_filter
from mytrading.strategies.inst_sell import s1_exit, should_take_partial_profit, white_line_exit
from mytrading.strategies.registry import register


@register("inst_accumulation")
class InstAccumulationStrategy(StrategyBase):
    """中小机构建仓法：周线过滤 + 日线B1 + 组合止损 + 放飞止盈"""

    name = "inst_accumulation"
    description = "中小机构建仓法（周线过滤 + 日线B1 + 分级止损）"

    def __init__(
        self,
        *,
        weekly_fast: int = 5,
        weekly_slow: int = 10,
        weekly_slope_weeks: int = 3,
        weekly_volume_window: int = 20,
        weekly_spike_lookback: int = 26,
        weekly_spike_ratio: float = 1.8,
        daily_pullback_window: int = 20,
        daily_pullback_pct: float = 0.03,
        daily_volume_ratio: float = 1.2,
        min_history_days: int = 120,
        # 止损与放飞参数
        price_stop_buffer: float = 0.01,
        time_stop_days: int = 3,
        time_stop_min_profit: float = 0.0,
        s1_volume_ratio: float = 2.0,
        s1_drop_pct: float = 0.03,
        ma_stop_period: int = 20,
        white_line_ma_period: int = 20,
        enable_trailing: bool = True,
        trail_activate_profit: float = 0.05,
        trail_pullback_pct: float = 0.03,
    ) -> None:
        self.weekly_fast = weekly_fast
        self.weekly_slow = weekly_slow
        self.weekly_slope_weeks = weekly_slope_weeks
        self.weekly_volume_window = weekly_volume_window
        self.weekly_spike_lookback = weekly_spike_lookback
        self.weekly_spike_ratio = weekly_spike_ratio
        self.daily_pullback_window = daily_pullback_window
        self.daily_pullback_pct = daily_pullback_pct
        self.daily_volume_ratio = daily_volume_ratio
        self.min_history_days = min_history_days
        self._min_signal_bars = min_history_days
        self._history_tail = max(
            min_history_days, (weekly_spike_lookback + weekly_volume_window) * 5 + 10,
        )
        super().__init__(
            weekly_fast=weekly_fast,
            weekly_slow=weekly_slow,
            weekly_slope_weeks=weekly_slope_weeks,
            weekly_volume_window=weekly_volume_window,
            weekly_spike_lookback=weekly_spike_lookback,
            weekly_spike_ratio=weekly_spike_ratio,
            daily_pullback_window=daily_pullback_window,
            daily_pullback_pct=daily_pullback_pct,
            daily_volume_ratio=daily_volume_ratio,
            min_history_days=min_history_days,
            price_stop_buffer=price_stop_buffer,
            time_stop_days=time_stop_days,
            time_stop_min_profit=time_stop_min_profit,
            s1_volume_ratio=s1_volume_ratio,
            s1_drop_pct=s1_drop_pct,
            ma_stop_period=ma_stop_period,
            white_line_ma_period=white_line_ma_period,
            enable_trailing=enable_trailing,
            trail_activate_profit=trail_activate_profit,
            trail_pullback_pct=trail_pullback_pct,
        )

    def _validate_params(self) -> None:
        int_params = {
            "weekly_fast": self.weekly_fast,
            "weekly_slow": self.weekly_slow,
            "weekly_slope_weeks": self.weekly_slope_weeks,
            "weekly_volume_window": self.weekly_volume_window,
            "weekly_spike_lookback": self.weekly_spike_lookback,
            "daily_pullback_window": self.daily_pullback_window,
            "min_history_days": self.min_history_days,
        }
        for k, v in int_params.items():
            if int(v) < 1:
                raise ValueError(f"{k} must be >= 1")

        if self.weekly_fast > self.weekly_slow:
            raise ValueError("weekly_fast should be <= weekly_slow")
        if not (0 < float(self.weekly_spike_ratio)):
            raise ValueError("weekly_spike_ratio must be > 0")
        if not (0 < float(self.daily_pullback_pct) < 1):
            raise ValueError("daily_pullback_pct must be in (0, 1)")
        if not (0 < float(self.daily_volume_ratio)):
            raise ValueError("daily_volume_ratio must be > 0")

    def precompute_signals(self, data, trading_days=None):
        return None

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        required = {"date", "open", "high", "low", "close", "volume"}
        if hist.empty or not required.issubset(hist.columns):
            return hist
        out = hist.copy()
        out["date"] = pd.to_datetime(out["date"], errors="coerce")
        out = out.dropna(subset=["date"]).sort_values("date")
        return out.tail(self._history_tail)

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        required = {"date", "open", "high", "low", "close", "volume"}
        if hist is None or hist.empty or not required.issubset(hist.columns):
            return False
        if len(hist) < self._min_signal_bars:
            return False
        return weekly_filter(
            hist,
            weekly_fast=self.weekly_fast,
            weekly_slow=self.weekly_slow,
            weekly_slope_weeks=self.weekly_slope_weeks,
            weekly_volume_window=self.weekly_volume_window,
            weekly_spike_lookback=self.weekly_spike_lookback,
            weekly_spike_ratio=self.weekly_spike_ratio,
        ) and daily_b1_trigger(
            hist,
            daily_pullback_window=self.daily_pullback_window,
            daily_pullback_pct=self.daily_pullback_pct,
            daily_volume_ratio=self.daily_volume_ratio,
        )

    def build_stop_loss(self) -> CompositeStopLoss:
        parts: list[Any] = [
            PriceStopLoss(
                buffer_pct=float(self.params.get("price_stop_buffer", 0.01)),
                use_close=True,
            ),
            TimeStopLoss(
                max_days=int(self.params.get("time_stop_days", 3)),
                min_profit=float(self.params.get("time_stop_min_profit", 0.0)),
            ),
            OpenPriceStopLoss(use_close=True),
        ]
        return CompositeStopLoss(parts)

    def get_stop_loss(self):
        return self.build_stop_loss()

    def get_profit_runner(self):
        return None

    def get_sell_signal(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str] | tuple[bool, str, float]:
        partial_taken = bool(position.entry_context.get("partial_taken", False))

        hit_s1, s1_reason = s1_exit(
            position, current_bar, history,
            volume_ratio=float(self.params.get("s1_volume_ratio", 2.0)),
            drop_pct=float(self.params.get("s1_drop_pct", 0.03)),
        )
        if hit_s1:
            return True, s1_reason, 1.0

        if not partial_taken:
            hit_partial, partial_reason = should_take_partial_profit(
                position, current_bar, history,
                enable_trailing=bool(self.params.get("enable_trailing", True)),
                activate_profit=float(self.params.get("trail_activate_profit", 0.05)),
                pullback_pct=float(self.params.get("trail_pullback_pct", 0.03)),
            )
            if hit_partial:
                position.entry_context["partial_taken"] = True
                return True, f"放飞减半: {partial_reason}", 0.5
            return False, ""

        period = int(self.params.get("white_line_ma_period", self.params.get("ma_stop_period", 20)))
        hit_white, white_reason = white_line_exit(
            current_bar, history, period=period,
        )
        if hit_white:
            return True, white_reason, 1.0
        return False, ""
