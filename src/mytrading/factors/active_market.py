from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd


@dataclass(frozen=True)
class ActiveMarketSnapshot:
    passed: bool
    active_amount: float
    change_pct: float
    consecutive_strong_days: int


def build_active_market_amount(data: dict[str, pd.DataFrame]) -> pd.Series:
    pieces: list[pd.DataFrame] = []
    for df in data.values():
        if df.empty or "date" not in df.columns or "amount" not in df.columns:
            continue
        part = df[["date", "amount"]].copy()
        part["date"] = pd.to_datetime(part["date"], errors="coerce").dt.date
        part["amount"] = pd.to_numeric(part["amount"], errors="coerce")
        pieces.append(part.dropna(subset=["date", "amount"]))
    if not pieces:
        return pd.Series(dtype=float)
    joined = pd.concat(pieces, ignore_index=True)
    return joined.groupby("date")["amount"].sum().sort_index()


def build_active_market_snapshot(
    active_amount: pd.Series,
    day: date,
    *,
    bull_threshold_pct: float = 0.023,
    strong_threshold_pct: float = 0.04,
) -> ActiveMarketSnapshot:
    if active_amount.empty or day not in active_amount.index:
        return ActiveMarketSnapshot(False, float("nan"), float("nan"), 0)
    ordered = active_amount.sort_index()
    changes = ordered.pct_change()
    change = float(changes.loc[day])
    recent = changes.loc[:day].tail(2)
    consecutive = int((recent >= strong_threshold_pct).sum()) if len(recent) == 2 else 0
    passed = bool(change >= bull_threshold_pct or consecutive == 2)
    return ActiveMarketSnapshot(bool(passed), float(ordered.loc[day]), change, consecutive)


def active_market_bullish_dates(
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
    *,
    bull_threshold_pct: float = 0.023,
    strong_threshold_pct: float = 0.04,
) -> set[date]:
    active_amount = build_active_market_amount(data)
    out: set[date] = set()
    for day in trading_days:
        snapshot = build_active_market_snapshot(
            active_amount,
            day,
            bull_threshold_pct=bull_threshold_pct,
            strong_threshold_pct=strong_threshold_pct,
        )
        if snapshot.passed:
            out.add(day)
    return out
