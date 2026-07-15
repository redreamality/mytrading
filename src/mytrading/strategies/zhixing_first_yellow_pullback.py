from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.factors import build_first_yellow_pullback_snapshot
from mytrading.stoploss import PositionInfo
from mytrading.strategies.base_methods import base_get_entry_context
from mytrading.strategies.first_yellow_pullback_exit import (
    first_yellow_pullback_sell_signal,
)
from mytrading.strategies.first_yellow_pullback_presentation import (
    first_yellow_pullback_exit_plan,
    first_yellow_pullback_trade_profile,
)
from mytrading.strategies.first_yellow_pullback_score import (
    SCORE_PROFILES,
    score_first_yellow_pullback,
)
from mytrading.strategies.first_yellow_pullback_stop import (
    build_first_yellow_pullback_stop,
)
from mytrading.strategies.registry import register
from mytrading.strategies.zhixing_blue_factor_strategies import BlueFactorStrategyBase
from mytrading.strategies.zhixing_first_yellow_pullback_precompute import (
    precompute_first_yellow_pullback_signals,
)


@register("zhixing_first_yellow_pullback")
class ZhixingFirstYellowPullbackStrategy(BlueFactorStrategyBase):
    description = "知行黄线首回踩：白线长期高于黄线后首次回踩并收回黄线"
    signal_family = "FIRST_YELLOW_PULLBACK"
    factor_hits = [
        "FIRST_YELLOW_PULLBACK",
        "WHITE_ABOVE_YELLOW",
        "FIRST_YELLOW_RECLAIM",
    ]

    def _validate_params(self) -> None:
        self.lookback_days = int(self.params.get("lookback_days", 120))
        self.min_white_above_days = int(self.params.get("min_white_above_days", 20))
        raw_reclaim = self.params.get("max_reclaim_days")
        self.max_reclaim_days = None if raw_reclaim is None else int(raw_reclaim)
        raw_breach = self.params.get("max_touch_breach_pct")
        self.max_touch_breach_pct = None if raw_breach is None else float(raw_breach)
        self.yellow_slope_days = int(self.params.get("yellow_slope_days", 0))
        self.min_yellow_slope_pct = float(self.params.get("min_yellow_slope_pct", -1.0))
        self.score_profile = str(self.params.get("score_profile", "duration"))
        self.stop_anchor = str(self.params.get("stop_anchor", "buy_bar"))
        self.stop_tick_buffer = float(self.params.get("stop_tick_buffer", 0.05))
        self.stop_use_close = bool(self.params.get("stop_use_close", True))
        self.fly_activate_profit = float(self.params.get("fly_activate_profit", 0.08))
        self.fly_pullback_pct = float(self.params.get("fly_pullback_pct", 0.05))
        self.fly_trim_ratio = float(self.params.get("fly_trim_ratio", 0.5))
        self.yellow_exit_confirm_days = int(self.params.get("yellow_exit_confirm_days", 2))
        self.white_exit_min_profit = float(self.params.get("white_exit_min_profit", 0.03))
        self.white_exit_confirm_days = int(self.params.get("white_exit_confirm_days", 1))
        if self.lookback_days < 2:
            raise ValueError("lookback_days must be at least 2")
        if not 1 <= self.min_white_above_days < self.lookback_days:
            raise ValueError("min_white_above_days must be between 1 and lookback_days")
        if self.max_reclaim_days is not None and self.max_reclaim_days < 0:
            raise ValueError("max_reclaim_days must be non-negative")
        if self.max_touch_breach_pct is not None and self.max_touch_breach_pct < 0:
            raise ValueError("max_touch_breach_pct must be non-negative")
        if self.yellow_slope_days < 0:
            raise ValueError("yellow_slope_days must be non-negative")
        if self.score_profile not in SCORE_PROFILES:
            raise ValueError(f"score_profile must be one of {sorted(SCORE_PROFILES)}")
        if self.stop_anchor not in {"buy_bar", "signal_bar"}:
            raise ValueError("stop_anchor must be buy_bar or signal_bar")
        if self.stop_tick_buffer < 0:
            raise ValueError("stop_tick_buffer must be non-negative")
        if not 0 < self.fly_activate_profit < 1 or not 0 < self.fly_pullback_pct < 1:
            raise ValueError("fly thresholds must be between 0 and 1")
        if not 0 <= self.fly_trim_ratio <= 1:
            raise ValueError("fly_trim_ratio must be between 0 and 1")
        if self.yellow_exit_confirm_days < 0:
            raise ValueError("yellow_exit_confirm_days must be non-negative")
        if self.white_exit_min_profit < 0 or self.white_exit_confirm_days < 0:
            raise ValueError("white exit parameters must be non-negative")

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        return hist.tail(self.lookback_days + 120)

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return bool(self._build_snapshot(hist).passed)

    def _build_snapshot(self, hist: pd.DataFrame):
        return build_first_yellow_pullback_snapshot(
            hist,
            lookback_days=self.lookback_days,
            min_white_above_days=self.min_white_above_days,
            max_reclaim_days=self.max_reclaim_days,
            max_touch_breach_pct=self.max_touch_breach_pct,
            yellow_slope_days=self.yellow_slope_days,
            min_yellow_slope_pct=self.min_yellow_slope_pct,
        )

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_first_yellow_pullback_signals(
            data,
            trading_days,
            lookback_days=self.lookback_days,
            min_white_above_days=self.min_white_above_days,
            max_reclaim_days=self.max_reclaim_days,
            max_touch_breach_pct=self.max_touch_breach_pct,
            yellow_slope_days=self.yellow_slope_days,
            min_yellow_slope_pct=self.min_yellow_slope_pct,
        )

    def _score_snapshot(self, snapshot) -> float:
        return score_first_yellow_pullback(snapshot, self.score_profile)

    def _rationale_snapshot(self, snapshot) -> list[str]:
        return [
            "黄线首回踩: "
            f"白线连续 {snapshot.white_above_days} 日高于黄线，"
            f"首次触碰后 {snapshot.reclaim_days} 日收回，"
            f"触碰深度 {snapshot.touch_breach_pct:.2%}，黄线斜率 {snapshot.yellow_slope_pct:.2%}。"
        ]

    def get_stop_loss(self):
        return build_first_yellow_pullback_stop(
            anchor=self.stop_anchor,
            tick_buffer=self.stop_tick_buffer,
            use_close=self.stop_use_close,
            yellow_confirm_days=self.yellow_exit_confirm_days,
        )

    def get_profit_runner(self):
        return None

    def get_sell_signal(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str] | tuple[bool, str, float]:
        return first_yellow_pullback_sell_signal(
            position,
            current_bar,
            history,
            fly_activate_profit=self.fly_activate_profit,
            fly_pullback_pct=self.fly_pullback_pct,
            fly_trim_ratio=self.fly_trim_ratio,
            white_exit_min_profit=self.white_exit_min_profit,
            white_exit_confirm_days=self.white_exit_confirm_days,
        )

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = base_get_entry_context(hist)
        context.update(
            {
                "signal_family": self.signal_family,
                "use_zhixing_lifecycle": False,
                "first_yellow_stop_anchor": self.stop_anchor,
                "first_yellow_fly_done": False,
                "first_yellow_white_armed": False,
            }
        )
        return context

    def get_initial_stop_price(self, hist: pd.DataFrame) -> float | None:
        if hist.empty:
            return None
        return float(hist["low"].iloc[-1]) - self.stop_tick_buffer

    def supports_structured_signals(self) -> bool:
        return True

    def get_trade_profile(self) -> dict[str, object]:
        return first_yellow_pullback_trade_profile(self.fly_trim_ratio, self.signal_family)

    def get_exit_plan(self) -> list[str]:
        return first_yellow_pullback_exit_plan(
            stop_anchor=self.stop_anchor,
            stop_tick_buffer=self.stop_tick_buffer,
            stop_use_close=self.stop_use_close,
            fly_activate_profit=self.fly_activate_profit,
            fly_pullback_pct=self.fly_pullback_pct,
            fly_trim_ratio=self.fly_trim_ratio,
            yellow_exit_confirm_days=self.yellow_exit_confirm_days,
            white_exit_min_profit=self.white_exit_min_profit,
            white_exit_confirm_days=self.white_exit_confirm_days,
        )
