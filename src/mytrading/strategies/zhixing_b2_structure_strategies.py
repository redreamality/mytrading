from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import Any

import pandas as pd

from mytrading.factors import (
    build_b2_disaster_rebuild_snapshot,
    build_b2_eager_move_snapshot,
)
from mytrading.strategies.registry import register
from mytrading.strategies.zhixing_b2_precompute import precompute_b2_confirmation_signals
from mytrading.strategies.zhixing_blue_factor_strategies import ZhixingB2Strategy


class B2StructureStrategyBase(ZhixingB2Strategy):
    factor_name = "B2_STRUCTURE"

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return super()._passes_filters(hist) and self._build_structure_snapshot(hist).passed

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        b2_signals = precompute_b2_confirmation_signals(
            data,
            trading_days,
            require_red_layer_uptrend=self.require_red_layer_uptrend,
        )
        out: dict[str, list[date]] = {}
        for code, dates in b2_signals.items():
            df = data.get(code)
            if df is None or df.empty:
                continue
            matched = [day for day in dates if self._passes_structure_on_day(df, day)]
            if matched:
                out[code] = matched
        return out

    def _passes_structure_on_day(self, df: pd.DataFrame, day: date) -> bool:
        dates = pd.to_datetime(df["date"], errors="coerce").dt.date
        hist = df[dates <= day]
        return not hist.empty and self._build_structure_snapshot(hist).passed

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return ["B2_CONFIRMATION", self.factor_name]

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        payload = super().get_factor_snapshots(hist)
        payload[self.factor_name.lower()] = asdict(self._build_structure_snapshot(hist))
        return payload

    def _build_structure_snapshot(self, hist: pd.DataFrame):
        raise NotImplementedError


@register("zhixing_b2_disaster_rebuild")
class ZhixingB2DisasterRebuildStrategy(B2StructureStrategyBase):
    description = "知行B2灾后重建：首波放量 + 缩量回踩黄线 + B2再确认"
    signal_family = "B2_DISASTER_REBUILD"
    factor_name = "B2_DISASTER_REBUILD"

    def _build_structure_snapshot(self, hist: pd.DataFrame):
        return build_b2_disaster_rebuild_snapshot(hist)

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        b2_score = super().get_signal_score(hist)
        snap = build_b2_disaster_rebuild_snapshot(hist)
        yellow_bonus = max(0.0, 0.03 - snap.pullback_yellow_distance_pct) * 100
        volume_bonus = max(0.0, 0.85 - snap.pullback_volume_ratio) * 10
        return b2_score + yellow_bonus + volume_bonus

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        snap = build_b2_disaster_rebuild_snapshot(hist)
        return [
            "B2灾后重建: "
            f"一门在 {abs(snap.prior_bull_offset)} 日前，"
            f"回踩黄线距离 {snap.pullback_yellow_distance_pct:.2%}，"
            f"回踩量比 {snap.pullback_volume_ratio:.2f}。"
        ]


@register("zhixing_b2_eager_move")
class ZhixingB2EagerMoveStrategy(B2StructureStrategyBase):
    description = "知行B2跃跃欲试：横盘平台 + 红肥绿瘦 + B2确认"
    signal_family = "B2_EAGER_MOVE"
    factor_name = "B2_EAGER_MOVE"

    def _build_structure_snapshot(self, hist: pd.DataFrame):
        return build_b2_eager_move_snapshot(hist)

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        b2_score = super().get_signal_score(hist)
        snap = build_b2_eager_move_snapshot(hist)
        red_bonus = min(snap.red_green_volume_ratio, 3.0) * 5
        range_bonus = max(0.0, 0.22 - snap.prior_range_pct) * 20
        return b2_score + red_bonus + range_bonus

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        snap = build_b2_eager_move_snapshot(hist)
        return [
            "B2跃跃欲试: "
            f"平台振幅 {snap.prior_range_pct:.2%}，"
            f"红绿量比 {snap.red_green_volume_ratio:.2f}，"
            f"试盘次数 {snap.prior_attempts}。"
        ]
