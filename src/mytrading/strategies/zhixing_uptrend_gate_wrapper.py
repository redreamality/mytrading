from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from mytrading.factors.zhixing_lines import (
    build_zhixing_uptrend_snapshot,
    get_zhixing_line_series,
)
from mytrading.strategies.base import StrategyBase


class ZhixingUptrendGatedStrategy(StrategyBase):
    def __init__(self, inner: StrategyBase) -> None:
        self.inner = inner
        self.name = inner.name
        self.description = inner.description
        self.params = inner.params
        self.logger = inner.logger

    def _validate_params(self) -> None:
        return None

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return _uptrend_passes(hist) and self.inner.select_single(hist)

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        table = self.inner.precompute_signals(data, trading_days)
        if table is None:
            return None
        return filter_signals_by_zhixing_uptrend(data, table)

    def select(self, date_input: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        picks = self.inner.select(date_input, data)
        target = _as_date(date_input)
        if target is None:
            return []
        filtered = filter_signals_by_zhixing_uptrend(
            data,
            {code: [target] for code in picks},
        )
        return [code for code in picks if code in filtered]

    def select_single(self, hist: pd.DataFrame) -> bool:
        return self._passes_filters(hist)

    def get_strategy_metadata(self) -> dict[str, Any]:
        payload = dict(self.inner.get_strategy_metadata())
        payload["zhixing_uptrend_gate"] = _gate_metadata()
        return payload

    def get_trade_profile(self) -> dict[str, object]:
        payload = dict(self.inner.get_trade_profile())
        payload["zhixing_uptrend_gate"] = _gate_metadata()
        return payload

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        hits = list(self.inner.get_factor_hits(hist))
        snapshot = build_zhixing_uptrend_snapshot(_ordered(hist))
        if snapshot.white_above_yellow:
            hits.append("ZX_WHITE_ABOVE_YELLOW")
        if snapshot.close_above_yellow:
            hits.append("CLOSE_ABOVE_ZX_YELLOW")
        return list(dict.fromkeys(hits))

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, object]:
        payload = dict(self.inner.get_factor_snapshots(hist))
        payload["zhixing_uptrend_gate"] = asdict(
            build_zhixing_uptrend_snapshot(_ordered(hist))
        )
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

    def get_initial_stop_price(self, hist: pd.DataFrame) -> float | None:
        return self.inner.get_initial_stop_price(hist)

    def get_exit_plan(self) -> list[str]:
        return self.inner.get_exit_plan()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


def filter_signals_by_zhixing_uptrend(
    data: dict[str, pd.DataFrame],
    signal_table: dict[str, list[date]],
) -> dict[str, list[date]]:
    filtered: dict[str, list[date]] = {}
    for code, signal_days in signal_table.items():
        if code not in data or not signal_days:
            continue
        allowed = _allowed_dates(data[code])
        kept = [day for day in signal_days if _as_date(day) in allowed]
        if kept:
            filtered[code] = kept
    return filtered


def _allowed_dates(df: pd.DataFrame) -> set[date]:
    ordered = _ordered(df)
    if ordered.empty or "close" not in ordered:
        return set()
    white, yellow = get_zhixing_line_series(ordered)
    closes = pd.to_numeric(ordered["close"], errors="coerce").to_numpy(dtype=float)
    white_values = pd.to_numeric(white, errors="coerce").to_numpy(dtype=float)
    yellow_values = pd.to_numeric(yellow, errors="coerce").to_numpy(dtype=float)
    mask = (
        np.isfinite(closes)
        & np.isfinite(white_values)
        & np.isfinite(yellow_values)
        & (white_values > yellow_values)
        & (closes > yellow_values)
    )
    dates = pd.to_datetime(ordered["date"], errors="coerce").dt.date.to_numpy()
    return {day for day in dates[mask] if isinstance(day, date)}


def _uptrend_passes(hist: pd.DataFrame) -> bool:
    if hist.empty:
        return False
    return bool(build_zhixing_uptrend_snapshot(_ordered(hist)).passed)


def _ordered(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "date" not in df:
        return df
    return df.iloc[pd.to_datetime(df["date"], errors="coerce").argsort()].reset_index(drop=True)


def _as_date(value) -> date | None:
    try:
        timestamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        return None
    return None if pd.isna(timestamp) else timestamp.date()


def _gate_metadata() -> dict[str, object]:
    return {
        "enabled": True,
        "rule": "ZXDQ > ZXDKX and close > ZXDKX",
        "missing_data": "block",
    }
