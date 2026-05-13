from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import Any

import pandas as pd

from mytrading.factors import (
    active_market_bullish_dates,
    build_b2_disaster_rebuild_snapshot,
    build_b2_eager_move_snapshot,
    build_double_thirty_snapshot,
)
from mytrading.strategies.registry import register
from mytrading.strategies.zhixing_b2_precompute import precompute_b2_confirmation_signals
from mytrading.strategies.zhixing_b2_structure_strategies import ZhixingB2EagerMoveStrategy
from mytrading.strategies.zhixing_blue_factor_strategies import ZhixingB2Strategy


class B2EagerQualityBase(ZhixingB2EagerMoveStrategy):
    require_double_thirty = False
    require_active_market = False

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if not super()._passes_filters(hist):
            return False
        if self.require_double_thirty:
            return build_double_thirty_snapshot(hist).passed
        return True

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        signals = super().precompute_signals(data, trading_days) or {}
        if self.require_double_thirty:
            signals = self._filter_double_thirty(data, signals)
        if self.require_active_market:
            bullish = active_market_bullish_dates(data, trading_days)
            signals = {code: [day for day in dates if day in bullish] for code, dates in signals.items()}
            signals = {code: dates for code, dates in signals.items() if dates}
        return signals

    def select(self, date_input: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        if not self.require_active_market:
            return super().select(date_input, data)
        target = date_input.date() if hasattr(date_input, "date") else date_input
        table = self.precompute_signals(data, [target]) or {}
        return [code for code, dates in table.items() if target in dates]

    def _filter_double_thirty(
        self,
        data: dict[str, pd.DataFrame],
        signals: dict[str, list[date]],
    ) -> dict[str, list[date]]:
        out: dict[str, list[date]] = {}
        for code, dates in signals.items():
            df = data.get(code)
            if df is None or df.empty:
                continue
            matched = [day for day in dates if self._passes_double_thirty_on_day(df, day)]
            if matched:
                out[code] = matched
        return out

    def _passes_double_thirty_on_day(self, df: pd.DataFrame, day: date) -> bool:
        dates = pd.to_datetime(df["date"], errors="coerce").dt.date
        hist = df[dates <= day]
        return not hist.empty and build_double_thirty_snapshot(hist).passed

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        hits = super().get_factor_hits(hist)
        if self.require_double_thirty:
            hits.append("DOUBLE_THIRTY")
        if self.require_active_market:
            hits.append("ACTIVE_MARKET")
        return hits

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        payload = super().get_factor_snapshots(hist)
        if self.require_double_thirty:
            payload["double_thirty"] = asdict(build_double_thirty_snapshot(hist))
        return payload


@register("zhixing_b2_eager_double30")
class ZhixingB2EagerDouble30Strategy(B2EagerQualityBase):
    description = "知行B2跃跃欲试 + 双30建仓波质量筛"
    signal_family = "B2_EAGER_DOUBLE30"
    factor_name = "B2_EAGER_DOUBLE30"
    require_double_thirty = True


@register("zhixing_b2_eager_active_market")
class ZhixingB2EagerActiveMarketStrategy(B2EagerQualityBase):
    description = "知行B2跃跃欲试 + 活跃市值红色层择时"
    signal_family = "B2_EAGER_ACTIVE_MARKET"
    factor_name = "B2_EAGER_ACTIVE_MARKET"
    require_active_market = True


@register("zhixing_b2_eager_double30_active")
class ZhixingB2EagerDouble30ActiveStrategy(B2EagerQualityBase):
    description = "知行B2跃跃欲试 + 双30 + 活跃市值"
    signal_family = "B2_EAGER_DOUBLE30_ACTIVE"
    factor_name = "B2_EAGER_DOUBLE30_ACTIVE"
    require_double_thirty = True
    require_active_market = True


@register("zhixing_b2_quality_suite")
class ZhixingB2QualitySuiteStrategy(B2EagerQualityBase):
    description = "知行B2质量组合：跃跃欲试双30或灾后重建"
    signal_family = "B2_QUALITY_SUITE"
    factor_name = "B2_QUALITY_SUITE"

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return ZhixingB2Strategy._passes_filters(self, hist) and self._passes_quality(hist)

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        signals = precompute_b2_confirmation_signals(
            data,
            trading_days,
            require_red_layer_uptrend=self.require_red_layer_uptrend,
        )
        out: dict[str, list[date]] = {}
        for code, dates in signals.items():
            df = data.get(code)
            if df is None or df.empty:
                continue
            matched = [day for day in dates if self._passes_quality_on_day(df, day)]
            if matched:
                out[code] = matched
        return out

    def _passes_quality_on_day(self, df: pd.DataFrame, day: date) -> bool:
        dates = pd.to_datetime(df["date"], errors="coerce").dt.date
        hist = df[dates <= day]
        return not hist.empty and self._passes_quality(hist)

    def _passes_quality(self, hist: pd.DataFrame) -> bool:
        eager = build_b2_eager_move_snapshot(hist).passed and build_double_thirty_snapshot(hist).passed
        return bool(eager or build_b2_disaster_rebuild_snapshot(hist).passed)

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        hits = ["B2_CONFIRMATION"]
        if build_b2_eager_move_snapshot(hist).passed and build_double_thirty_snapshot(hist).passed:
            hits.extend(["B2_EAGER_MOVE", "DOUBLE_THIRTY"])
        if build_b2_disaster_rebuild_snapshot(hist).passed:
            hits.append("B2_DISASTER_REBUILD")
        return hits

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        payload = ZhixingB2Strategy.get_factor_snapshots(self, hist)
        payload["b2_eager_move"] = asdict(build_b2_eager_move_snapshot(hist))
        payload["double_thirty"] = asdict(build_double_thirty_snapshot(hist))
        payload["b2_disaster_rebuild"] = asdict(build_b2_disaster_rebuild_snapshot(hist))
        return payload

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        b2_score = ZhixingB2Strategy.get_signal_score(self, hist)
        eager = build_b2_eager_move_snapshot(hist)
        double30 = build_double_thirty_snapshot(hist)
        disaster = build_b2_disaster_rebuild_snapshot(hist)
        eager_bonus = min(eager.red_green_volume_ratio, 3.0) * 5 if eager.passed and double30.passed else 0.0
        disaster_bonus = max(0.0, 0.03 - disaster.pullback_yellow_distance_pct) * 100 if disaster.passed else 0.0
        return b2_score + max(eager_bonus, disaster_bonus)

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        reasons = ZhixingB2Strategy.get_signal_rationale(self, hist)
        if build_b2_eager_move_snapshot(hist).passed and build_double_thirty_snapshot(hist).passed:
            reasons.append("质量分支: 跃跃欲试叠加双30建仓波。")
        if build_b2_disaster_rebuild_snapshot(hist).passed:
            reasons.append("质量分支: 灾后重建。")
        return reasons
