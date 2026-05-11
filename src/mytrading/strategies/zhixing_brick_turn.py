from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from mytrading.factors import BrickTurnParams, build_brick_turn_snapshot
from mytrading.stoploss import CompositeStopLoss, PriceStopLoss, S1StopLoss, TimeStopLoss
from mytrading.strategies.registry import register
from mytrading.strategies.zhixing_blue_factor_strategies import BlueFactorStrategyBase
from mytrading.strategies.zhixing_brick_turn_precompute import precompute_brick_turn_signals


@register("zhixing_brick_turn")
class ZhixingBrickTurnStrategy(BlueFactorStrategyBase):
    description = "知行砖型图：绿转红 + 强红砖 + 白线在黄线上"
    signal_family = "BRICK_TURN"
    factor_hits = ["BRICK_TURN", "GREEN_TO_RED", "STRONG_RED_BRICK", "WHITE_ABOVE_YELLOW"]
    patience_days = 2
    no_rise_action = "sell"
    no_rise_trim_ratio = 1.0

    def _validate_params(self) -> None:
        self.brick_params = BrickTurnParams(
            min_previous_green=int(self.params.get("min_previous_green", 4)),
            strong_body_ratio=float(self.params.get("strong_body_ratio", 2 / 3)),
            max_lower_wick_ratio=float(self.params.get("max_lower_wick_ratio", 0.25)),
            volume_lookback=int(self.params.get("volume_lookback", 5)),
            min_volume_ratio=float(self.params.get("min_volume_ratio", 1.0)),
            max_volume_ratio=float(self.params.get("max_volume_ratio", 25.0)),
            overheated_gap_pct=float(self.params.get("overheated_gap_pct", 0.04)),
            overheated_volume_ratio=float(self.params.get("overheated_volume_ratio", 25.0)),
            max_yellow_distance_pct=float(self.params.get("max_yellow_distance_pct", 0.10)),
            limit_up_pct=float(self.params.get("limit_up_pct", 0.095)),
            min_limit_up_volume_ratio=float(self.params.get("min_limit_up_volume_ratio", 1.0)),
            turn_count=int(self.params.get("turn_count", 4)),
        )
        self.max_holding_days = int(self.params.get("max_holding_days", 6))
        self.trim_after_red_bricks = int(self.params.get("trim_after_red_bricks", 4))

    def _build_snapshot(self, hist: pd.DataFrame):
        return build_brick_turn_snapshot(hist, params=self.brick_params)

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_brick_turn_signals(
            data,
            trading_days,
            params=self.brick_params,
            require_red_layer_uptrend=self.require_red_layer_uptrend,
        )

    def _score_snapshot(self, snapshot) -> float:
        cover_bonus = 8.0 if snapshot.covers_previous_green else 0.0
        cycle_bonus = 6.0 if snapshot.cycle_ready else 0.0
        return snapshot.body_ratio * 100 + snapshot.previous_green_count * 4 + snapshot.volume_ratio * 3 + cover_bonus + cycle_bonus

    def _rationale_snapshot(self, snapshot) -> list[str]:
        return [
            "砖型图绿转红: "
            f"绿砖{snapshot.previous_green_count}块，"
            f"实体占比{snapshot.body_ratio:.0%}，"
            f"量比{snapshot.volume_ratio:.2f}，"
            f"距黄线{snapshot.yellow_distance_pct:.2%}，"
            f"白线上黄线之上{snapshot.white_above_yellow}。"
        ]

    def get_stop_loss(self):
        return CompositeStopLoss([
            PriceStopLoss(buffer_pct=0.0, use_close=True),
            TimeStopLoss(max_days=2, min_profit=0.0),
            S1StopLoss(volume_ratio=2.0, drop_pct=0.03),
        ])

    def get_profit_runner(self):
        return None

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = super().get_entry_context(hist)
        context.update(
            {
                "no_rise_action": "sell",
                "no_rise_trim_ratio": 1.0,
                "fly_activate_profit": 0.05,
                "brick_max_holding_days": self.max_holding_days,
            }
        )
        return context

    def get_sell_signal(
        self,
        position,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str] | tuple[bool, str, float]:
        snapshot = build_brick_turn_snapshot(history, params=self.brick_params)
        if snapshot.current_color == "green":
            return True, "砖型图翻绿退出", 1.0
        if self._holding_days(position, current_bar, history) >= self.max_holding_days:
            return True, f"砖型图超短线持仓到期: {self.max_holding_days}天", 1.0
        if self._should_trim_four_red(position.entry_context, snapshot):
            position.entry_context["brick_four_red_trim_done"] = True
            return True, f"四块红砖放飞减仓: 连续红砖{snapshot.consecutive_red}块", 0.5
        return False, "", 1.0

    def _should_trim_four_red(self, entry_context: dict[str, Any], snapshot) -> bool:
        return (
            snapshot.consecutive_red >= self.trim_after_red_bricks
            and not entry_context.get("brick_four_red_trim_done", False)
        )

    def _holding_days(self, position, current_bar: pd.Series, history: pd.DataFrame) -> int:
        current_date = current_bar["date"]
        if hasattr(current_date, "date"):
            current_date = current_date.date()
        dates = history["date"].apply(lambda value: value.date() if hasattr(value, "date") else value)
        return int(len(dates[(dates > position.buy_date) & (dates <= current_date)]))
