from __future__ import annotations

import pandas as pd

from mytrading.factors import evaluate_release_profit
from mytrading.factors.zhixing_lines import get_zhixing_line_series
from mytrading.stoploss import PositionInfo


def first_yellow_pullback_sell_signal(
    position: PositionInfo,
    current_bar: pd.Series,
    history: pd.DataFrame,
    *,
    fly_activate_profit: float,
    fly_pullback_pct: float,
    fly_trim_ratio: float,
    white_exit_min_profit: float,
    white_exit_confirm_days: int,
) -> tuple[bool, str] | tuple[bool, str, float]:
    if fly_trim_ratio > 0 and not position.entry_context.get("first_yellow_fly_done", False):
        release = evaluate_release_profit(
            position,
            history,
            activate_profit=fly_activate_profit,
            pullback_pct=fly_pullback_pct,
        )
        if release.triggered:
            position.entry_context["first_yellow_fly_done"] = True
            return (
                True,
                f"首回踩放飞: 收盘 {release.close_price:.2f} < 回撤线 {release.trail_price:.2f} "
                f"(峰值 {release.peak_price:.2f})。",
                fly_trim_ratio,
            )

    if white_exit_confirm_days < 1:
        return False, ""
    held, white = _held_prices_and_white(position, history)
    if held.empty or not _white_exit_armed(position, held, white, white_exit_min_profit):
        return False, ""
    recent_close = held["close"].astype(float).tail(white_exit_confirm_days)
    recent_white = white.tail(white_exit_confirm_days).astype(float)
    if len(recent_close) < white_exit_confirm_days or not bool((recent_close < recent_white).all()):
        return False, ""
    close_price = float(current_bar["close"])
    white_price = float(recent_white.iloc[-1])
    return True, (
        f"首回踩白线止盈: 连续 {white_exit_confirm_days} 日收盘低于白线，"
        f"{close_price:.2f} < {white_price:.2f}。"
    )


def _held_prices_and_white(
    position: PositionInfo,
    history: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series]:
    ordered = history.sort_values("date").reset_index(drop=True)
    white, _ = get_zhixing_line_series(ordered)
    dates = pd.to_datetime(ordered["date"]).dt.date
    mask = dates >= position.buy_date
    held = ordered.loc[mask].reset_index(drop=True)
    return held, white.loc[mask].reset_index(drop=True)


def _white_exit_armed(
    position: PositionInfo,
    held: pd.DataFrame,
    white: pd.Series,
    min_profit: float,
) -> bool:
    if position.entry_context.get("first_yellow_white_armed", False):
        return True
    closes = held["close"].astype(float)
    returns = closes / position.buy_price - 1.0
    armed = bool(((returns >= min_profit) & (closes >= white.astype(float))).any())
    if armed:
        position.entry_context["first_yellow_white_armed"] = True
    return armed
