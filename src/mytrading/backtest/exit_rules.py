from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd

from mytrading.close_decision.model_portfolio import ModelPosition
from mytrading.close_decision.zhixing_lifecycle import evaluate_zhixing_lifecycle
from mytrading.stoploss import PositionInfo


@dataclass(frozen=True)
class ExitDecision:
    should_exit: bool
    reason: str = ""
    sell_ratio: float = 0.0
    reason_key: str | None = None
    decision_layer: str | None = None
    reason_context: dict[str, Any] | None = None


def check_should_sell(
    strategy,
    position,
    current_bar: pd.Series,
    history: pd.DataFrame,
    current_date: date,
    config,
) -> ExitDecision:
    current_price = float(current_bar["close"])
    holding_days = (current_date - position.buy_date).days
    return_pct = (current_price - position.buy_price) / position.buy_price
    position_info = PositionInfo(
        code=position.code,
        buy_date=position.buy_date,
        buy_price=position.buy_price,
        shares=position.shares,
        entry_context=position.entry_context,
    )

    if position.stop_loss:
        should_exit, reason = position.stop_loss.should_exit(position_info, current_bar, history)
        if should_exit:
            return ExitDecision(True, reason, 1.0, "strategy_stop_loss", "risk")
    if config.stop_loss and return_pct <= -config.stop_loss:
        return ExitDecision(True, f"配置止损: {return_pct:.2%}", 1.0, "config_stop_loss", "risk")

    lifecycle = evaluate_zhixing_lifecycle(_to_model_position(position), history)
    if lifecycle is not None:
        position.entry_context = lifecycle.updated_context
        return ExitDecision(
            lifecycle.action in {"sell", "trim"},
            lifecycle.reason_lines[0] if lifecycle.reason_lines else "",
            lifecycle.sell_ratio if lifecycle.action == "trim" else 1.0,
            lifecycle.reason_key,
            lifecycle.decision_layer,
            lifecycle.reason_context,
        )

    signal = strategy.get_sell_signal(position_info, current_bar, history)
    if isinstance(signal, tuple) and len(signal) == 3:
        should_exit, reason, sell_ratio = signal
    else:
        should_exit, reason = signal
        sell_ratio = 1.0
    if should_exit:
        ratio = max(0.0, min(float(sell_ratio), 1.0))
        if ratio <= 0:
            return ExitDecision(False)
        reason_key = "strategy_trim_signal" if ratio < 1.0 else "strategy_sell_signal"
        return ExitDecision(True, str(reason), ratio, reason_key, "strategy")

    if position.profit_runner:
        should_exit, reason = position.profit_runner.should_exit(position_info, current_bar, history)
        if should_exit:
            return ExitDecision(True, reason, 1.0, "profit_runner_exit", "yellow")
    if config.take_profit and return_pct >= config.take_profit:
        return ExitDecision(True, f"止盈: {return_pct:.2%}", 1.0, "take_profit", "yellow")
    if (not position.stop_loss and not position.profit_runner) and holding_days >= config.holding_days:
        return ExitDecision(True, f"持仓到期: {holding_days}天", 1.0, "holding_days_exit", "time")
    return ExitDecision(False)


def _to_model_position(position) -> ModelPosition:
    return ModelPosition(
        code=position.code,
        strategy_name=position.strategy_name,
        strategy_alias=position.strategy_name,
        signal_family=position.entry_context.get("signal_family"),
        strategy_params={},
        entry_date=position.buy_date.isoformat(),
        entry_price=position.buy_price,
        shares=position.shares,
        current_price=position.buy_price,
        entry_context=dict(position.entry_context),
        initial_stop_price=position.entry_context.get("entry_low"),
        initial_stop_source="entry_context_low",
        exit_plan=[],
        profile={},
        rationale=[],
        factor_hits=list(position.entry_context.get("_factor_hits", [])),
        factor_snapshots=dict(position.entry_context.get("_factor_snapshots", {})),
    )
