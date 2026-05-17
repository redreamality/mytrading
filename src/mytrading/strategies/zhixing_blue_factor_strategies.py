from __future__ import annotations
from abc import abstractmethod
from dataclasses import asdict
from datetime import date
from typing import Any
import pandas as pd
from mytrading.factors import (
    build_b2_confirmation_snapshot,
    build_b2_parallel_snapshot,
    build_b3_basic_snapshot,
    build_pull_ticket_snapshot,
    build_zhixing_uptrend_snapshot,
)
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.base_methods import base_get_entry_context
from mytrading.strategies.registry import register
from mytrading.strategies.zhixing_b2_precompute import precompute_b2_confirmation_signals
from mytrading.strategies.zhixing_b2_parallel_precompute import precompute_b2_parallel_signals

class BlueFactorStrategyBase(StrategyBase):
    signal_family = "BLUE"
    factor_hits: list[str] = []
    patience_days = 2
    no_rise_action = "trim"
    no_rise_trim_ratio = 0.5
    require_red_layer_uptrend: bool = True

    def _validate_params(self) -> None:
        return None

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if self.require_red_layer_uptrend and not build_zhixing_uptrend_snapshot(hist).passed:
            return False
        return bool(self._build_snapshot(hist).passed)

    @abstractmethod
    def _build_snapshot(self, hist: pd.DataFrame):
        raise NotImplementedError

    @abstractmethod
    def _score_snapshot(self, snapshot) -> float:
        raise NotImplementedError

    @abstractmethod
    def _rationale_snapshot(self, snapshot) -> list[str]:
        raise NotImplementedError

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return list(self.factor_hits)

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        return self._rationale_snapshot(self._build_snapshot(hist))

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        return self._score_snapshot(self._build_snapshot(hist))

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        return {self.signal_family.lower(): asdict(self._build_snapshot(hist))}

    def precompute_signals(self, data: dict[str, pd.DataFrame], trading_days: list[date]) -> dict[str, list[date]] | None:
        if not trading_days:
            return {}
        day_set = set(trading_days)
        signals: dict[str, list[date]] = {}
        for code, df in data.items():
            ordered = df.sort_values("date").reset_index(drop=True)
            dates = pd.to_datetime(ordered["date"]).dt.date
            hits = [day for idx, day in enumerate(dates) if day in day_set and self._passes_filters(ordered.iloc[: idx + 1])]
            if hits:
                signals[code] = hits
        return signals

    def get_trade_profile(self) -> dict[str, Any]:
        return {
            "universe": "A股日线股票池，由知行蓝色层因子组合定义。",
            "holding_profile": "偏知行模块公开版节奏。",
            "target_weight": 0.2,
            "signal_family": self.signal_family,
        }

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = base_get_entry_context(hist)
        context.update(
            {
                "signal_family": self.signal_family,
                "use_zhixing_lifecycle": True,
                "patience_days": self.patience_days,
                "no_rise_action": self.no_rise_action,
                "no_rise_trim_ratio": self.no_rise_trim_ratio,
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


@register("zhixing_b2")
class ZhixingB2Strategy(BlueFactorStrategyBase):
    description = "知行B2：确认阳线 + 放量 + J<55"
    signal_family = "B2"
    factor_hits = ["B2_CONFIRMATION", "LONG_BULLISH_BAR", "VOLUME_CONFIRM"]

    def _build_snapshot(self, hist: pd.DataFrame):
        return build_b2_confirmation_snapshot(hist)

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_b2_confirmation_signals(
            data,
            trading_days,
            require_red_layer_uptrend=self.require_red_layer_uptrend,
        )

    def _score_snapshot(self, snapshot) -> float:
        return snapshot.pct_change * 100 + snapshot.volume_ratio * 5 + max(0.0, 55 - snapshot.j_value)

    def _rationale_snapshot(self, snapshot) -> list[str]:
        return [f"B2确认: 涨幅 {snapshot.pct_change:.2%}，J值 {snapshot.j_value:.2f}，量比 {snapshot.volume_ratio:.2f}。"]


@register("zhixing_b2_parallel")
class ZhixingB2ParallelStrategy(BlueFactorStrategyBase):
    description = "知行B2平行重炮：一门长阳 + 缩量调整 + 二门确认"
    signal_family = "B2_PARALLEL"
    factor_hits = ["B2_PARALLEL", "PARALLEL_CANNON", "VOLUME_CONTRACTION"]

    def _build_snapshot(self, hist: pd.DataFrame):
        return build_b2_parallel_snapshot(hist)

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_b2_parallel_signals(
            data,
            trading_days,
            require_red_layer_uptrend=self.require_red_layer_uptrend,
        )

    def _score_snapshot(self, snapshot) -> float:
        contraction = max(0.0, 1.0 - snapshot.consolidation_max_vol_ratio) * 10
        center_shift = max(0.0, snapshot.center_shift_pct) * 20
        return (
            snapshot.today_pct_change * 100
            + snapshot.first_bull_pct_change * 80
            + snapshot.today_volume_ratio * 4
            + contraction
            + center_shift
        )

    def _rationale_snapshot(self, snapshot) -> list[str]:
        return [
            "B2平行重炮: "
            f"一门在 {abs(snapshot.first_bull_offset)} 日前，"
            f"今日涨幅 {snapshot.today_pct_change:.2%}，"
            f"中段缩量比 {snapshot.consolidation_max_vol_ratio:.2f}。"
        ]


@register("zhixing_b3_basic")
class ZhixingB3BasicStrategy(BlueFactorStrategyBase):
    description = "知行B3基础版：大阳到场 + 缩量承接"
    signal_family = "B3"
    factor_hits = ["B3_BASIC", "LEAD_BULLISH_BAR", "VOLUME_CONTRACTION"]
    patience_days = 3

    def _build_snapshot(self, hist: pd.DataFrame):
        return build_b3_basic_snapshot(hist)

    def _score_snapshot(self, snapshot) -> float:
        return snapshot.lead_pct_change * 100 + max(0.0, 1 - snapshot.follow_volume_ratio) * 10

    def _rationale_snapshot(self, snapshot) -> list[str]:
        return [f"B3基础版: 领涨阳线 {snapshot.lead_pct_change:.2%}，次日量比 {snapshot.follow_volume_ratio:.2f}。"]


@register("zhixing_pull_ticket")
class ZhixingPullTicketStrategy(BlueFactorStrategyBase):
    description = "知行补票：RSI>80 + K跌破30"
    signal_family = "PULL_TICKET"
    factor_hits = ["PULL_TICKET", "RSI_HIGH", "K_CROSS_DOWN_30"]

    def _build_snapshot(self, hist: pd.DataFrame):
        return build_pull_ticket_snapshot(hist)

    def _score_snapshot(self, snapshot) -> float:
        return snapshot.rsi_value + max(0.0, 30 - snapshot.k_value) * 2

    def _rationale_snapshot(self, snapshot) -> list[str]:
        return [f"补票信号: RSI {snapshot.rsi_value:.2f}，K值 {snapshot.k_prev:.2f}->{snapshot.k_value:.2f} 跌破30。"]

