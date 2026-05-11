from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import Any

import pandas as pd

from mytrading.factors import (
    KeyKBreakoutParams,
    build_b2_confirmation_snapshot,
    build_key_k_breakout_snapshot,
    build_zhixing_uptrend_snapshot,
)
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.base_methods import base_get_entry_context
from mytrading.strategies.registry import register
from mytrading.strategies.zhixing_key_k_precompute import (
    precompute_b2_key_k_signals,
    precompute_key_k_breakout_signals,
)


@register("zhixing_key_k_breakout")
class ZhixingKeyKBreakoutStrategy(StrategyBase):
    description = "知行关键K：放量中大阳突破管理区间"
    signal_family = "KEY_K_BREAKOUT"
    require_red_layer_uptrend = True

    def __init__(self, **params: Any) -> None:
        self.factor_params = KeyKBreakoutParams(**params)
        super().__init__(**params)

    def _validate_params(self) -> None:
        if self.factor_params.lookback < 5:
            raise ValueError("lookback must be at least 5")
        if self.factor_params.min_volume_ratio <= 0:
            raise ValueError("min_volume_ratio must be positive")

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if self.require_red_layer_uptrend and not build_zhixing_uptrend_snapshot(hist).passed:
            return False
        return build_key_k_breakout_snapshot(hist, params=self.factor_params).passed

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_key_k_breakout_signals(
            data,
            trading_days,
            params=self.factor_params,
            require_red_layer_uptrend=self.require_red_layer_uptrend,
        )

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return ["KEY_K_BREAKOUT", "VOLUME_CONFIRM", "RANGE_BREAKOUT"]

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        snapshot = build_key_k_breakout_snapshot(hist, params=self.factor_params)
        return (
            snapshot.pct_change * 100
            + snapshot.volume_ratio * 6
            + max(0.0, snapshot.breakout_margin_pct) * 60
        )

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        snapshot = build_key_k_breakout_snapshot(hist, params=self.factor_params)
        return [
            "关键K突破: "
            f"涨幅 {snapshot.pct_change:.2%}，"
            f"量比 {snapshot.volume_ratio:.2f}，"
            f"突破前高 {snapshot.breakout_margin_pct:.2%}。"
        ]

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        snapshot = build_key_k_breakout_snapshot(hist, params=self.factor_params)
        return {"key_k_breakout": asdict(snapshot)}

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = base_get_entry_context(hist)
        snapshot = build_key_k_breakout_snapshot(hist, params=self.factor_params)
        context.update(
            {
                "signal_family": self.signal_family,
                "key_k_high": snapshot.management_high,
                "key_k_low": snapshot.management_low,
                "key_k_mid": snapshot.management_mid,
                "use_zhixing_lifecycle": True,
                "patience_days": 2,
                "fly_activate_profit": 0.05,
                "fly_pullback_pct": 0.03,
            }
        )
        return context

    def get_trade_profile(self) -> dict[str, Any]:
        return {
            "universe": "A股日线股票池，按关键K突破形态过滤。",
            "holding_profile": "突破管理区间后用知行黄色层保护。",
            "target_weight": 0.2,
            "signal_family": self.signal_family,
        }


@register("zhixing_b2_key_k")
class ZhixingB2KeyKStrategy(ZhixingKeyKBreakoutStrategy):
    description = "知行B2关键K：B2确认阳线 + 放量突破管理区间"
    signal_family = "B2_KEY_K"

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return (
            super()._passes_filters(hist)
            and build_b2_confirmation_snapshot(hist).passed
        )

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_b2_key_k_signals(
            data,
            trading_days,
            params=self.factor_params,
            require_red_layer_uptrend=self.require_red_layer_uptrend,
        )

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return ["B2_CONFIRMATION", "KEY_K_BREAKOUT", "RANGE_BREAKOUT"]

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        key_k = build_key_k_breakout_snapshot(hist, params=self.factor_params)
        b2 = build_b2_confirmation_snapshot(hist)
        return (
            key_k.pct_change * 100
            + key_k.volume_ratio * 5
            + max(0.0, key_k.breakout_margin_pct) * 60
            + max(0.0, 55 - b2.j_value)
        )

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        key_k = build_key_k_breakout_snapshot(hist, params=self.factor_params)
        b2 = build_b2_confirmation_snapshot(hist)
        return [
            "B2关键K: "
            f"涨幅 {key_k.pct_change:.2%}，"
            f"量比 {key_k.volume_ratio:.2f}，"
            f"J值 {b2.j_value:.2f}，"
            f"突破前高 {key_k.breakout_margin_pct:.2%}。"
        ]

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        return {
            "key_k_breakout": asdict(
                build_key_k_breakout_snapshot(hist, params=self.factor_params)
            ),
            "b2_confirmation": asdict(build_b2_confirmation_snapshot(hist)),
        }
