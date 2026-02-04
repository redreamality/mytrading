"""
组合止损条件
"""
from __future__ import annotations

import pandas as pd

from mytrading.stoploss.base import PositionInfo, StopLossCondition


class CompositeStopLoss(StopLossCondition):
    """组合止损：任一条件触发即止损"""

    def __init__(self, conditions: list[StopLossCondition]) -> None:
        """
        Parameters
        ----------
        conditions : list[StopLossCondition]
            止损条件列表
        """
        self.conditions = conditions

    def should_exit(
        self, position: PositionInfo, current_bar: pd.Series, history: pd.DataFrame
    ) -> tuple[bool, str]:
        for cond in self.conditions:
            should, reason = cond.should_exit(position, current_bar, history)
            if should:
                return True, reason
        return False, ""

    def __repr__(self) -> str:
        conds_str = ", ".join(repr(c) for c in self.conditions)
        return f"CompositeStopLoss([{conds_str}])"
