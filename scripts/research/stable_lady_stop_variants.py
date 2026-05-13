from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from mytrading.factors.yellow_layer import update_punch_through_state
from mytrading.factors.zhixing_lines import build_zhixing_line_snapshot
from mytrading.stoploss import StopLossCondition, TickStopLoss
from mytrading.strategies.bbi_kdj import BBIKDJStrategy


VARIANTS = (
    "tick_close",
    "white_close",
    "yellow_close",
    "yellow_punch",
    "opponent_reclaim",
    "opponent_reclaim_volume",
    "line_lifecycle",
    "no_initial_stop",
)


VARIANT_DESCRIPTIONS = {
    "tick_close": "买入 K 低点下方 0.05 元，按收盘触发",
    "white_close": "收盘跌破白线即止损",
    "yellow_close": "收盘跌破黄线即止损",
    "yellow_punch": "首次跌破黄线记录当日低点，后续收盘跌破该低点退出",
    "opponent_reclaim": "跌破黄线先观察，2 日内未收回、跌破击穿低点或收回后再破则退出",
    "opponent_reclaim_volume": "在 opponent_reclaim 基础上，收回需要击穿或收回阶段有放量承接",
    "line_lifecycle": "当前初始止损 + 启用白线/黄线生命周期防线",
    "no_initial_stop": "不设初始价格止损，只保留策略自身卖出和生命周期规则",
}


class LineCloseStopLoss(StopLossCondition):
    def __init__(self, line: str) -> None:
        self.line = line

    def should_exit(self, position, current_bar: pd.Series, history: pd.DataFrame):
        snapshot = build_zhixing_line_snapshot(history)
        if snapshot is None:
            return False, ""
        value = snapshot.white_line if self.line == "white" else snapshot.yellow_line
        if float(current_bar["close"]) < float(value):
            name = "白线" if self.line == "white" else "黄线"
            close = float(current_bar["close"])
            return True, f"{name}止损: 收盘 {close:.2f} < {name} {value:.2f}"
        return False, ""


class YellowPunchStopLoss(StopLossCondition):
    def should_exit(self, position, current_bar: pd.Series, history: pd.DataFrame):
        next_context, snapshot = update_punch_through_state(position.entry_context, history)
        position.entry_context.update(next_context)
        if snapshot.triggered_exit:
            return True, f"黄线击穿失败止损: 收盘跌破阈值 {float(snapshot.threshold):.2f}"
        return False, ""


class OpponentPunchStopLoss(StopLossCondition):
    def __init__(self, *, require_volume_support: bool = False, reclaim_days: int = 2) -> None:
        self.require_volume_support = require_volume_support
        self.reclaim_days = reclaim_days

    def should_exit(self, position, current_bar: pd.Series, history: pd.DataFrame):
        snapshot = build_zhixing_line_snapshot(history)
        if snapshot is None:
            return False, ""
        context = position.entry_context
        close = float(current_bar["close"])
        yellow = float(snapshot.yellow_line)
        if context.get("opponent_punch_reclaimed") and close < yellow:
            return True, f"斩杀线止损: 击穿收回后再次跌破黄线 {yellow:.2f}"
        if close < yellow and not context.get("opponent_punch_active"):
            _start_opponent_watch(context, current_bar, history, self.require_volume_support)
            return False, ""
        if not context.get("opponent_punch_active"):
            return False, ""
        threshold = float(context["opponent_punch_threshold"])
        if close < threshold:
            return True, f"斩杀线止损: 收盘 {close:.2f} 跌破击穿低点 {threshold:.2f}"
        bars = len(history) - int(context["opponent_punch_start_len"])
        if close >= yellow and self._has_support(context, history):
            context["opponent_punch_active"] = False
            context["opponent_punch_reclaimed"] = True
            return False, ""
        if bars > self.reclaim_days:
            return True, f"斩杀线止损: {self.reclaim_days}日内未有效收回黄线 {yellow:.2f}"
        return False, ""

    def _has_support(self, context: dict, history: pd.DataFrame) -> bool:
        if not self.require_volume_support:
            return True
        return bool(context.get("opponent_punch_break_volume_support") or _volume_support(history))


def _start_opponent_watch(
    context: dict,
    current_bar: pd.Series,
    history: pd.DataFrame,
    require_volume_support: bool,
) -> None:
    context["opponent_punch_active"] = True
    context["opponent_punch_threshold"] = float(current_bar["low"])
    context["opponent_punch_start_len"] = len(history)
    if require_volume_support:
        context["opponent_punch_break_volume_support"] = _volume_support(history)


def _volume_support(history: pd.DataFrame, window: int = 5, ratio: float = 1.0) -> bool:
    if "volume" not in history.columns or len(history) <= 1:
        return True
    previous = history["volume"].astype(float).iloc[:-1].tail(window)
    if previous.empty or float(previous.mean()) <= 0:
        return True
    return float(history["volume"].iloc[-1]) >= float(previous.mean()) * ratio


class StopVariantStrategy(BBIKDJStrategy):
    def __init__(
        self,
        variant: str,
        *,
        signal_table: dict[str, list[date]] | None = None,
        **params: Any,
    ) -> None:
        self.variant = variant
        self._signal_table = signal_table
        super().__init__(**params)
        self.name = f"bbi_kdj_{variant}"

    def precompute_signals(self, data, trading_days):
        if self._signal_table is not None:
            return self._signal_table
        return super().precompute_signals(data, trading_days)

    def get_stop_loss(self):
        if self.variant == "tick_close":
            return TickStopLoss(tick_buffer=0.05, use_close=True)
        if self.variant == "white_close":
            return LineCloseStopLoss("white")
        if self.variant == "yellow_close":
            return LineCloseStopLoss("yellow")
        if self.variant == "yellow_punch":
            return YellowPunchStopLoss()
        if self.variant == "opponent_reclaim":
            return OpponentPunchStopLoss()
        if self.variant == "opponent_reclaim_volume":
            return OpponentPunchStopLoss(require_volume_support=True)
        if self.variant == "line_lifecycle":
            return TickStopLoss(tick_buffer=0.05, use_close=True)
        if self.variant == "no_initial_stop":
            return None
        raise ValueError(f"Unknown variant: {self.variant}")

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = super().get_entry_context(hist)
        if self.variant == "line_lifecycle":
            context["use_line_defense_lifecycle"] = True
        return context
