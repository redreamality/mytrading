from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from mytrading.strategies.base import StrategyBase


class SignalOverlayStrategy(StrategyBase):
    name = "signal_overlay"
    description = "主策略 + 辅助信号确认"

    def __init__(
        self,
        base: StrategyBase,
        overlays: list[StrategyBase],
        *,
        lookback_days: int = 0,
    ) -> None:
        self.base = base
        self.overlays = overlays
        self.lookback_days = int(lookback_days)
        overlay_names = "_".join(item.name for item in overlays)
        self.name = f"{base.name}_with_{overlay_names}" if overlay_names else base.name
        self.description = f"{base.description} + {overlay_names}"
        super().__init__(base=base.name, overlays=overlay_names, lookback_days=lookback_days)

    def _validate_params(self) -> None:
        if self.lookback_days < 0:
            raise ValueError("lookback_days must be >= 0")
        if not self.overlays:
            raise ValueError("overlays must not be empty")

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if not self.base.select_single(hist):
            return False
        return all(self._overlay_recently_passed(item, hist) for item in self.overlays)

    def _overlay_recently_passed(self, overlay: StrategyBase, hist: pd.DataFrame) -> bool:
        if hist.empty:
            return False
        window = hist.tail(self.lookback_days + 1)
        for idx in range(len(window)):
            current = hist.loc[: window.index[idx]]
            if overlay.select_single(current):
                return True
        return False

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        base_table = self.base.precompute_signals(data, trading_days)
        overlay_tables = [item.precompute_signals(data, trading_days) for item in self.overlays]
        if base_table is None or any(item is None for item in overlay_tables):
            return None
        index = {day: idx for idx, day in enumerate(sorted(trading_days))}
        filtered: dict[str, list[date]] = {}
        for code, days in base_table.items():
            hits = [
                day for day in days
                if all(self._has_recent(table.get(code, []), day, index) for table in overlay_tables)
            ]
            if hits:
                filtered[code] = hits
        return filtered

    def _has_recent(self, overlay_days: list[date], base_day: date, index: dict[date, int]) -> bool:
        if base_day not in index:
            return False
        base_idx = index[base_day]
        return any(
            day in index and 0 <= base_idx - index[day] <= self.lookback_days
            for day in overlay_days
        )

    def get_stop_loss(self):
        return self.base.get_stop_loss()

    def get_profit_runner(self):
        return self.base.get_profit_runner()

    def get_sell_signal(self, position, current_bar, history):
        return self.base.get_sell_signal(position, current_bar, history)

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = self.base.get_entry_context(hist)
        context["confirm_signals"] = [item.name for item in self.overlays]
        context["confirm_lookback_days"] = self.lookback_days
        return context

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        bonus = sum(item.get_signal_score(hist) for item in self.overlays)
        return self.base.get_signal_score(hist) + bonus * 0.01

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        hits = list(self.base.get_factor_hits(hist))
        hits.extend(f"CONFIRMED_BY_{item.name.upper()}" for item in self.overlays)
        return hits

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        payload = dict(self.base.get_factor_snapshots(hist))
        for item in self.overlays:
            payload[f"confirm_{item.name}"] = item.get_factor_snapshots(hist)
        return payload

    def get_trade_profile(self) -> dict[str, Any]:
        profile = dict(self.base.get_trade_profile())
        profile["confirm_signals"] = [item.name for item in self.overlays]
        profile["confirm_lookback_days"] = self.lookback_days
        return profile
