from __future__ import annotations

from dataclasses import asdict
from datetime import date

import pandas as pd

from mytrading.factors import build_b1_setup_snapshot, score_b1_setup, summarize_b1_setup
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.base_methods import base_get_entry_context
from mytrading.strategies.bbi_kdj_exit import stable_lady_sell_signal
from mytrading.strategies.bbi_kdj_metadata import (
    fill_pit_factor_hits,
    fill_pit_factor_snapshots,
    fill_pit_score_bonus,
    stable_lady_exit_plan,
    stable_lady_factor_hits,
    stable_lady_trade_profile,
)
from mytrading.strategies.bbi_kdj_precompute import (
    check_bbi_uptrend_fast,
    precompute_bbi_kdj_signals,
)
from mytrading.strategies.registry import register
from mytrading.stoploss import TickStopLoss


@register("bbi_kdj")
class BBIKDJStrategy(StrategyBase):
    name = "bbi_kdj"
    description = "少妇战法稳定版：B1 + BBI平/上 + 贴近BBI + 盈亏比"

    def __init__(
        self,
        j_threshold: float = 13,
        bbi_min_window: int = 20,
        max_window: int = 60,
        price_range_pct: float = 0.5,
        bbi_q_threshold: float = 0.1,
        j_q_threshold: float = 0.10,
        bbi_near_pct: float = 0.03,
        stop_buffer_pct: float = 0.015,
        min_reward_risk: float = 3.0,
        target_lookback: int = 60,
        bbi_flat_tolerance_pct: float = 0.003,
        profit_bbi_distance_pct: float = 0.05,
        profit_j_threshold: float = 80.0,
    ) -> None:
        self.j_threshold = j_threshold
        self.bbi_min_window = bbi_min_window
        self.max_window = max_window
        self.price_range_pct = price_range_pct
        self.bbi_q_threshold = bbi_q_threshold
        self.j_q_threshold = j_q_threshold
        self.bbi_near_pct = bbi_near_pct
        self.stop_buffer_pct = stop_buffer_pct
        self.min_reward_risk = min_reward_risk
        self.target_lookback = target_lookback
        self.bbi_flat_tolerance_pct = bbi_flat_tolerance_pct
        self.profit_bbi_distance_pct = profit_bbi_distance_pct
        self.profit_j_threshold = profit_j_threshold
        super().__init__(
            j_threshold=j_threshold,
            bbi_min_window=bbi_min_window,
            max_window=max_window,
            price_range_pct=price_range_pct,
            bbi_q_threshold=bbi_q_threshold,
            j_q_threshold=j_q_threshold,
            bbi_near_pct=bbi_near_pct,
            stop_buffer_pct=stop_buffer_pct,
            min_reward_risk=min_reward_risk,
            target_lookback=target_lookback,
            bbi_flat_tolerance_pct=bbi_flat_tolerance_pct,
            profit_bbi_distance_pct=profit_bbi_distance_pct,
            profit_j_threshold=profit_j_threshold,
        )

    def _validate_params(self) -> None:
        if self.bbi_min_window < 1:
            raise ValueError("bbi_min_window must be >= 1")
        if self.max_window < self.bbi_min_window:
            raise ValueError("max_window must be >= bbi_min_window")
        if self.j_threshold > 13:
            raise ValueError("j_threshold must be <= 13 for stable lady B1")
        if self.min_reward_risk <= 0:
            raise ValueError("min_reward_risk must be > 0")

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        return hist.tail(self.max_window + 20)

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return self._build_factor(hist).passed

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
            bbi_near_pct=self.bbi_near_pct,
            stop_buffer_pct=self.stop_buffer_pct,
            min_reward_risk=self.min_reward_risk,
            target_lookback=self.target_lookback,
            bbi_flat_tolerance_pct=self.bbi_flat_tolerance_pct,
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
    ) -> tuple[bool, str] | tuple[bool, str, float]:
        return stable_lady_sell_signal(
            position,
            current_bar,
            history,
            max_window=self.max_window,
            profit_bbi_distance_pct=self.profit_bbi_distance_pct,
            profit_j_threshold=self.profit_j_threshold,
        )

    def get_stop_loss(self):
        return TickStopLoss(tick_buffer=0.05, use_close=True)

    def get_profit_runner(self):
        return None

    def supports_structured_signals(self) -> bool:
        return True

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        return summarize_b1_setup(self._build_factor(hist))

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        return score_b1_setup(self._build_factor(hist)) + fill_pit_score_bonus(hist)

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return stable_lady_factor_hits(self._build_factor(hist)) + fill_pit_factor_hits(hist)

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, object]:
        return {"b1_setup": asdict(self._build_factor(hist)), **fill_pit_factor_snapshots(hist)}

    def get_trade_profile(self) -> dict[str, object]:
        return stable_lady_trade_profile()

    def get_exit_plan(self) -> list[str]:
        return stable_lady_exit_plan()

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = base_get_entry_context(hist)
        context.update(
            {
                "signal_family": "B1",
                "use_zhixing_lifecycle": True,
                "use_release_profit_lifecycle": False,
                "use_line_defense_lifecycle": False,
                "patience_days": 3,
                "no_rise_action": "sell",
                "s1_volume_ratio": 2.0,
                "s1_drop_pct": 0.03,
                "drip_trim_ratio": 0.33,
                "stop_buffer_pct": self.stop_buffer_pct,
            }
        )
        return context

    def get_initial_stop_price(self, hist: pd.DataFrame) -> float | None:
        context = self.get_entry_context(hist)
        if "entry_low" not in context:
            return None
        return float(context["entry_low"]) - 0.05

    def _build_factor(self, hist: pd.DataFrame):
        return build_b1_setup_snapshot(
            hist,
            bbi_min_window=self.bbi_min_window,
            max_window=self.max_window,
            price_range_pct=self.price_range_pct,
            bbi_q_threshold=self.bbi_q_threshold,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
            bbi_near_pct=self.bbi_near_pct,
            stop_buffer_pct=self.stop_buffer_pct,
            min_reward_risk=self.min_reward_risk,
            target_lookback=self.target_lookback,
            bbi_flat_tolerance_pct=self.bbi_flat_tolerance_pct,
        )
