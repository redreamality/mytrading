from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from mytrading.market_data.active_market_gate import (
    ActiveMarketGateDecision,
    ActiveMarketRedLayerGate,
)
from mytrading.strategies.base import StrategyBase


class RedLayerGatedStrategy(StrategyBase):
    def __init__(self, inner: StrategyBase, gate: ActiveMarketRedLayerGate) -> None:
        self.inner = inner
        self.gate = gate
        self.name = inner.name
        self.description = inner.description
        self.params = inner.params
        self.logger = inner.logger
        self._filtered_count = 0
        self._last_decisions: dict[str, dict[str, Any]] = {}

    def _validate_params(self) -> None:
        return None

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if hist.empty or not self.inner._passes_filters(hist):
            return False
        return self.gate.decision_for(_latest_date(hist)).allowed

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        table = self.inner.precompute_signals(data, trading_days)
        if table is None:
            return None
        out: dict[str, list[date]] = {}
        for code, dates in table.items():
            kept = [day for day in dates if self._allow(day, filtered_size=1)]
            if kept:
                out[code] = kept
        return out

    def select(self, date_input: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        picks = self.inner.select(date_input, data)
        target = date_input.date() if hasattr(date_input, "date") else date_input
        return picks if self._allow(target, filtered_size=len(picks)) else []

    def select_single(self, hist: pd.DataFrame) -> bool:
        return self._passes_filters(hist)

    def get_strategy_metadata(self) -> dict[str, Any]:
        payload = dict(self.inner.get_strategy_metadata())
        payload["red_layer_gate"] = self._gate_report()
        return payload

    def get_trade_profile(self) -> dict[str, Any]:
        profile = dict(self.inner.get_trade_profile())
        profile["red_layer_gate"] = self._gate_report()
        return profile

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        payload = dict(self.inner.get_factor_snapshots(hist))
        payload["red_layer_gate"] = self.gate.decision_for(_latest_date(hist)).to_dict()
        return payload

    def get_stop_loss(self):
        return self.inner.get_stop_loss()

    def get_profit_runner(self):
        return self.inner.get_profit_runner()

    def get_sell_signal(self, position, current_bar: pd.Series, history: pd.DataFrame):
        return self.inner.get_sell_signal(position, current_bar, history)

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        return self.inner.get_entry_context(hist)

    def supports_structured_signals(self) -> bool:
        return self.inner.supports_structured_signals()

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        return self.inner.get_signal_rationale(hist)

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        return self.inner.get_signal_score(hist)

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return self.inner.get_factor_hits(hist)

    def get_initial_stop_price(self, hist: pd.DataFrame) -> float | None:
        return self.inner.get_initial_stop_price(hist)

    def get_exit_plan(self) -> list[str]:
        return self.inner.get_exit_plan()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)

    def _allow(self, day: date, *, filtered_size: int) -> bool:
        decision = self.gate.decision_for(day)
        self._last_decisions[day.isoformat()] = decision.to_dict()
        if decision.allowed:
            return True
        self._filtered_count += filtered_size
        return False

    def _gate_report(self) -> dict[str, Any]:
        report = self.gate.metadata()
        report["filtered_count"] = self._filtered_count
        report["last_decisions"] = self._last_decisions
        return report


def _latest_date(hist: pd.DataFrame) -> date:
    value = hist["date"].iloc[-1]
    if hasattr(value, "date"):
        return value.date()
    if isinstance(value, str):
        return pd.Timestamp(value).date()
    return value
