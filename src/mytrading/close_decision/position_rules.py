from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.close_decision.model_portfolio import ModelPosition


def normalize_sell_signal(signal: tuple) -> tuple[bool, str, float]:
    if isinstance(signal, tuple) and len(signal) == 3:
        should_exit, reason, sell_ratio = signal
    else:
        should_exit, reason = signal
        sell_ratio = 1.0
    ratio = max(0.0, min(float(sell_ratio), 1.0))
    return bool(should_exit), str(reason), ratio


def refresh_position_profile(
    position: ModelPosition,
    candidate: TradeCandidate | None,
) -> None:
    if candidate is None:
        return
    if candidate.initial_stop_price is not None:
        current_stop = position.initial_stop_price or candidate.initial_stop_price
        position.initial_stop_price = max(current_stop, candidate.initial_stop_price)
    position.exit_plan = list(candidate.exit_plan)
    position.profile = dict(candidate.profile)
    position.rationale = list(candidate.rationale)
    position.signal_family = candidate.signal_family
    position.factor_hits = list(candidate.factor_hits or [])
    position.factor_snapshots = dict(candidate.factor_snapshots or {})


def history_until(df: pd.DataFrame | None, decision_date: date) -> pd.DataFrame | None:
    if df is None:
        return None
    return df[df["date"] <= decision_date]


def extract_lifecycle_state(entry_context: dict) -> dict:
    keys = (
        "signal_family",
        "patience_days",
        "release_profit_done",
        "use_release_profit_lifecycle",
        "use_line_defense_lifecycle",
        "lady_first_trim_done",
        "lady_second_trim_done",
        "drip_done",
        "yellow_punch_through_threshold",
        "post_rise_exit_activate_profit",
        "use_zhixing_lifecycle",
    )
    return {key: entry_context[key] for key in keys if key in entry_context}
