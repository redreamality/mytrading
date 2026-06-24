from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from mytrading.close_decision.model_portfolio import ModelPosition
from mytrading.factors import (
    evaluate_drip_exit,
    evaluate_line_defense,
    evaluate_no_rise,
    evaluate_post_profit_round_trip,
    evaluate_profit_turn_loss,
    evaluate_release_profit,
    evaluate_s1_exit,
    update_punch_through_state,
)
from mytrading.factors.profit_activation import (
    DEFAULT_POST_RISE_EXIT_ACTIVATE_PROFIT,
    post_rise_exit_activated,
)


@dataclass(frozen=True)
class LifecycleDecision:
    action: str
    reason_key: str
    reason_lines: list[str]
    reason_context: dict[str, Any]
    updated_context: dict[str, Any]
    sell_ratio: float = 1.0
    decision_layer: str = "yellow"


def evaluate_zhixing_lifecycle(
    position: ModelPosition,
    history: pd.DataFrame,
) -> LifecycleDecision | None:
    context = dict(position.entry_context)
    if not context.get("use_zhixing_lifecycle", False):
        return None

    position_info = position.to_position_info()
    patience_days = int(context.get("patience_days", 2))
    no_rise = evaluate_no_rise(position_info, history, patience_days=patience_days)
    if no_rise.triggered:
        action = str(context.get("no_rise_action", "sell"))
        reason = (
            f"没涨触发: 持仓{no_rise.holding_days}天，区间收益 {no_rise.min_return_pct:.2%} ~ {no_rise.max_return_pct:.2%}。"
        )
        if action == "trim":
            return LifecycleDecision(
                action="trim",
                reason_key="no_rise_trim",
                reason_lines=[reason],
                reason_context={"holding_days": no_rise.holding_days},
                updated_context=context,
                sell_ratio=float(context.get("no_rise_trim_ratio", 0.5)),
            )
        return LifecycleDecision(
            action="sell",
            reason_key="no_rise_exit",
            reason_lines=[reason],
            reason_context={"holding_days": no_rise.holding_days},
            updated_context=context,
        )

    post_profit_round_trip = evaluate_post_profit_round_trip(position_info, history.iloc[-1], context)
    if post_profit_round_trip.triggered:
        return LifecycleDecision(
            action="sell",
            reason_key="post_profit_round_trip",
            reason_lines=[f"放飞后回到买入价: 当前收益 {post_profit_round_trip.current_return_pct:.2%}。"],
            reason_context={"current_return_pct": post_profit_round_trip.current_return_pct},
            updated_context=context,
        )

    profit_turn_loss = evaluate_profit_turn_loss(position_info, history.iloc[-1], history)
    if profit_turn_loss.triggered:
        return LifecycleDecision(
            action="sell",
            reason_key="profit_turn_loss",
            reason_lines=[f"盈转亏触发: 峰值收益 {profit_turn_loss.peak_return_pct:.2%}，当前收益 {profit_turn_loss.current_return_pct:.2%}。"],
            reason_context={"peak_return_pct": profit_turn_loss.peak_return_pct},
            updated_context=context,
        )

    if context.get("use_release_profit_lifecycle", True) and not context.get("release_profit_done", False):
        release_profit = evaluate_release_profit(
            position_info,
            history,
            activate_profit=float(context.get("fly_activate_profit", 0.06)),
            pullback_pct=float(context.get("fly_pullback_pct", 0.03)),
        )
        if release_profit.triggered:
            next_context = dict(context)
            next_context["release_profit_done"] = True
            return LifecycleDecision(
                action="trim",
                reason_key="release_profit_trim",
                reason_lines=[f"放飞触发: 收盘 {release_profit.close_price:.2f} < 回撤线 {release_profit.trail_price:.2f}。"],
                reason_context={"peak_price": release_profit.peak_price},
                updated_context=next_context,
                sell_ratio=float(context.get("fly_trim_ratio", 0.5)),
            )

    s1_snapshot = evaluate_s1_exit(
        position_info,
        history.iloc[-1],
        history,
        volume_ratio=float(context.get("s1_volume_ratio", 2.0)),
        drop_pct=float(context.get("s1_drop_pct", 0.03)),
    )
    if s1_snapshot.triggered:
        return LifecycleDecision(
            action="sell",
            reason_key="s1_exit",
            reason_lines=[f"S1触发: {s1_snapshot.reason}"],
            reason_context={},
            updated_context=context,
        )

    if not context.get("drip_done", False):
        drip = evaluate_drip_exit(history)
        if drip.triggered:
            next_context = dict(context)
            next_context["drip_done"] = True
            return LifecycleDecision(
                action="trim",
                reason_key="drip_trim",
                reason_lines=[f"滴滴触发: 阶梯量比 {drip.ladder_ratio:.2f}，放量倍数 {drip.volume_ratio:.2f}。"],
                reason_context={"ladder_ratio": drip.ladder_ratio},
                updated_context=next_context,
                sell_ratio=float(context.get("drip_trim_ratio", 0.33)),
            )

    if context.get("use_line_defense_lifecycle", True) and post_rise_exit_activated(
        position_info,
        history,
        activate_profit=float(
            context.get("post_rise_exit_activate_profit", DEFAULT_POST_RISE_EXIT_ACTIVATE_PROFIT)
        ),
    ):
        line_defense = evaluate_line_defense(history)
        context, punch = update_punch_through_state(context, history)
        if punch.triggered_exit:
            return LifecycleDecision(
                action="sell",
                reason_key="yellow_line_punch_through_failed",
                reason_lines=[f"黄线击穿失败: 收盘跌破阈值 {float(punch.threshold):.2f}。"],
                reason_context={"threshold": punch.threshold},
                updated_context=context,
            )
        if line_defense and line_defense.close_below_yellow and punch.started_today:
            return LifecycleDecision(
                action="hold",
                reason_key="yellow_line_watch",
                reason_lines=[f"首次跌破黄线，记录击穿阈值 {float(punch.threshold):.2f}，继续观察。"],
                reason_context={"threshold": punch.threshold},
                updated_context=context,
            )
        if line_defense and line_defense.close_below_white:
            return LifecycleDecision(
                action="sell",
                reason_key="white_line_exit",
                reason_lines=[f"跌破白线: 收盘 {line_defense.close_price:.2f} < 白线 {line_defense.white_line:.2f}。"],
                reason_context={"white_line": line_defense.white_line},
                updated_context=context,
            )
    return None
