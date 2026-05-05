from __future__ import annotations

import re
from datetime import date

import pandas as pd

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.strategies import StrategyBase


def build_candidates_for_strategies(
    *,
    strategies: list[StrategyBase],
    decision_date: date,
    data: dict[str, pd.DataFrame],
) -> list[TradeCandidate]:
    ts_date = pd.Timestamp(decision_date)
    candidates: list[TradeCandidate] = []
    for strategy in strategies:
        for code in strategy.select(ts_date, data):
            hist = _history_until(data[code], decision_date)
            if hist.empty:
                continue
            candidates.append(_build_candidate(strategy, code, decision_date, hist))
    candidates.sort(key=lambda item: (-item.score, item.code, item.strategy_name))
    return candidates


def _build_candidate(
    strategy: StrategyBase,
    code: str,
    decision_date: date,
    hist: pd.DataFrame,
) -> TradeCandidate:
    entry_context = dict(strategy.get_entry_context(hist))
    profile = dict(strategy.get_trade_profile())
    factor_hits = list(strategy.get_factor_hits(hist))
    factor_snapshots = dict(strategy.get_factor_snapshots(hist))
    stop_price = strategy.get_initial_stop_price(hist)
    if stop_price is None and "entry_low" in entry_context:
        stop_price = float(entry_context["entry_low"])
    return TradeCandidate(
        code=code,
        signal_date=decision_date.isoformat(),
        strategy_name=strategy.name,
        strategy_alias=_strategy_alias(strategy.description),
        signal_family=entry_context.get("signal_family") or profile.get("signal_family"),
        strategy_params=dict(strategy.params),
        close_price=float(hist["close"].iloc[-1]),
        score=float(strategy.get_signal_score(hist)),
        rationale=list(strategy.get_signal_rationale(hist)),
        entry_context=entry_context,
        initial_stop_price=stop_price,
        initial_stop_source="entry_context_low" if stop_price is not None else "unresolved",
        exit_plan=list(strategy.get_exit_plan()),
        profile=profile,
        factor_hits=factor_hits,
        factor_snapshots=factor_snapshots,
        legacy_adapter=not strategy.supports_structured_signals(),
    )


def _history_until(df: pd.DataFrame, decision_date: date) -> pd.DataFrame:
    date_cmp = decision_date
    if df["date"].dtype == "object":
        sample = df["date"].dropna().iloc[0] if df["date"].notna().any() else None
        if isinstance(sample, str):
            converted = pd.to_datetime(df["date"], errors="coerce").dt.date
            return df[converted <= date_cmp]
    return df[df["date"] <= date_cmp]


def _strategy_alias(description: str) -> str:
    return re.split(r"[：（]", description, maxsplit=1)[0]
