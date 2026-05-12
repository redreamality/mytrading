from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import Any

import pandas as pd

from mytrading.factors import active_market_bullish_dates, build_double_thirty_snapshot
from mytrading.strategies.registry import register
from mytrading.strategies.zhixing_b2_structure_strategies import ZhixingB2EagerMoveStrategy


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
