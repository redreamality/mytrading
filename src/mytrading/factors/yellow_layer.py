"""
黄色层持仓应对因子
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from mytrading.factors.zhixing_lines import build_zhixing_line_snapshot
from mytrading.stoploss import PositionInfo


@dataclass(frozen=True)
class NoRiseSnapshot:
    triggered: bool
    holding_days: int
    max_return_pct: float
    min_return_pct: float


@dataclass(frozen=True)
class ProfitTurnLossSnapshot:
    triggered: bool
    peak_return_pct: float
    current_return_pct: float


@dataclass(frozen=True)
class PostProfitRoundTripSnapshot:
    triggered: bool
    current_return_pct: float


@dataclass(frozen=True)
class LineDefenseSnapshot:
    close_price: float
    white_line: float
    yellow_line: float
    close_below_white: bool
    close_below_yellow: bool


@dataclass(frozen=True)
class PunchThroughSnapshot:
    threshold: float | None
    started_today: bool
    close_below_threshold: bool
    triggered_exit: bool


def evaluate_no_rise(
    position: PositionInfo,
    history: pd.DataFrame,
    *,
    patience_days: int,
    cost_band_pct: float = 0.01,
) -> NoRiseSnapshot:
    held = _held_history(position, history)
    if held.empty:
        return NoRiseSnapshot(False, 0, 0.0, 0.0)
    returns = held["close"].astype(float) / position.buy_price - 1.0
    holding_days = max(len(held) - 1, 0)
    max_return = float(returns.max())
    min_return = float(returns.min())
    triggered = (
        holding_days >= patience_days
        and max_return <= cost_band_pct
        and min_return >= -cost_band_pct
    )
    return NoRiseSnapshot(triggered, holding_days, max_return, min_return)


def evaluate_profit_turn_loss(
    position: PositionInfo,
    current_bar: pd.Series,
    history: pd.DataFrame,
) -> ProfitTurnLossSnapshot:
    held = _held_history(position, history)
    if held.empty:
        return ProfitTurnLossSnapshot(False, 0.0, 0.0)
    peak_return = float(held["close"].astype(float).max() / position.buy_price - 1.0)
    current_return = float(current_bar["close"]) / position.buy_price - 1.0
    triggered = peak_return > 0 and current_return < 0
    return ProfitTurnLossSnapshot(triggered, peak_return, current_return)


def evaluate_post_profit_round_trip(
    position: PositionInfo,
    current_bar: pd.Series,
    entry_context: dict,
) -> PostProfitRoundTripSnapshot:
    current_return = float(current_bar["close"]) / position.buy_price - 1.0
    has_released_profit = any(
        bool(entry_context.get(key, False))
        for key in ("release_profit_done", "lady_first_trim_done", "lady_second_trim_done")
    )
    return PostProfitRoundTripSnapshot(
        has_released_profit and current_return <= 0,
        current_return,
    )


def evaluate_line_defense(history: pd.DataFrame) -> LineDefenseSnapshot | None:
    snapshot = build_zhixing_line_snapshot(history)
    if snapshot is None:
        return None
    return LineDefenseSnapshot(
        close_price=snapshot.close_price,
        white_line=snapshot.white_line,
        yellow_line=snapshot.yellow_line,
        close_below_white=not snapshot.price_above_white,
        close_below_yellow=not snapshot.price_above_yellow,
    )


def update_punch_through_state(
    entry_context: dict,
    history: pd.DataFrame,
) -> tuple[dict, PunchThroughSnapshot]:
    next_context = dict(entry_context)
    line_snapshot = evaluate_line_defense(history)
    if line_snapshot is None:
        return next_context, PunchThroughSnapshot(None, False, False, False)

    threshold = next_context.get("yellow_punch_through_threshold")
    started_today = False
    if line_snapshot.close_below_yellow and threshold is None:
        threshold = float(history["low"].iloc[-1])
        next_context["yellow_punch_through_threshold"] = threshold
        started_today = True

    close_below_threshold = threshold is not None and line_snapshot.close_price < float(threshold)
    return next_context, PunchThroughSnapshot(
        None if threshold is None else float(threshold),
        started_today,
        close_below_threshold,
        close_below_threshold,
    )


def _held_history(position: PositionInfo, history: pd.DataFrame) -> pd.DataFrame:
    if history.empty:
        return history
    if history["date"].dtype == "object":
        return history[history["date"] >= position.buy_date]
    return history[history["date"] >= pd.Timestamp(position.buy_date)]
