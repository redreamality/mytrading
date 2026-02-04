"""
止损条件抽象基类
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from mytrading.stoploss.base import StopLossCondition


@dataclass
class PositionInfo:
    """持仓信息（用于止损判断）"""

    code: str
    buy_date: date
    buy_price: float
    shares: int
    entry_context: dict  # 买入时的上下文（如 B1 最低价）


class StopLossCondition(ABC):
    """止损条件抽象基类"""

    @abstractmethod
    def should_exit(
        self, position: PositionInfo, current_bar: pd.Series, history: pd.DataFrame
    ) -> tuple[bool, str]:
        """
        判断是否应该止损

        Parameters
        ----------
        position : PositionInfo
            持仓信息
        current_bar : pd.Series
            当前 K 线数据
        history : pd.DataFrame
            历史 K 线数据（包含当前 bar）

        Returns
        -------
        tuple[bool, str]
            (是否止损, 原因)
        """
        pass

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}()"
