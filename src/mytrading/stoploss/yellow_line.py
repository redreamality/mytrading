from __future__ import annotations

import pandas as pd

from mytrading.factors.zhixing_lines import get_zhixing_line_series
from mytrading.stoploss.base import PositionInfo, StopLossCondition


class YellowLineConfirmStopLoss(StopLossCondition):
    def __init__(self, confirm_days: int = 2) -> None:
        self.confirm_days = confirm_days

    def should_exit(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str]:
        if self.confirm_days < 1 or history.empty:
            return False, ""
        ordered = history.sort_values("date").reset_index(drop=True)
        _, yellow = get_zhixing_line_series(ordered)
        dates = pd.to_datetime(ordered["date"]).dt.date
        mask = dates >= position.buy_date
        held_close = ordered.loc[mask, "close"].astype(float).reset_index(drop=True)
        held_yellow = yellow.loc[mask].astype(float).reset_index(drop=True)
        recent_close = held_close.tail(self.confirm_days)
        recent_yellow = held_yellow.tail(self.confirm_days)
        if len(recent_close) < self.confirm_days:
            return False, ""
        if not bool((recent_close < recent_yellow).all()):
            return False, ""
        close_price = float(current_bar["close"])
        yellow_price = float(recent_yellow.iloc[-1])
        return True, (
            f"黄线止损: 连续 {self.confirm_days} 日收盘低于黄线，"
            f"{close_price:.2f} < {yellow_price:.2f}。"
        )

    def __repr__(self) -> str:
        return f"YellowLineConfirmStopLoss(confirm_days={self.confirm_days})"
