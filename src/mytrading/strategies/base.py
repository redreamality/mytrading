# ABOUTME: 选股策略抽象基类，定义 select/select_single/precompute_signals 等核心接口，
# 所有策略（如 bbi_kdj, peak_kdj 等）必须继承此类并实现 _validate_params 和 _passes_filters。
"""
选股策略基类
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING, Any

import pandas as pd

from mytrading.strategies.base_methods import (
    base_get_entry_context,
    base_get_profit_runner,
    base_get_sell_signal,
    base_get_stop_loss,
    base_select,
    base_select_single,
)

if TYPE_CHECKING:
    from mytrading.stoploss import PositionInfo, StopLossCondition


class StrategyBase(ABC):
    """
    选股策略抽象基类

    所有选股策略必须继承此类并实现：
    - _validate_params(): 验证参数有效性
    - _passes_filters(): 单支股票过滤逻辑
    """

    name: str = "base"
    description: str = "Base strategy"

    def __init__(self, **params: Any) -> None:
        self.params = params
        self.logger = logging.getLogger(self.__class__.__name__)
        self._validate_params()

    @abstractmethod
    def _validate_params(self) -> None:
        pass

    @abstractmethod
    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        pass

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        return hist

    def _get_required_history_length(self) -> int:
        return getattr(self, "max_window", 60) + 20

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return None

    def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        return base_select(self, date, data)

    def select_single(self, hist: pd.DataFrame) -> bool:
        return base_select_single(self, hist)

    def get_stop_loss(self) -> StopLossCondition | None:
        return base_get_stop_loss()

    def get_profit_runner(self) -> StopLossCondition | None:
        return base_get_profit_runner()

    def get_sell_signal(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str] | tuple[bool, str, float]:
        return base_get_sell_signal(position, current_bar, history)

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        return base_get_entry_context(hist)

    def supports_structured_signals(self) -> bool:
        return False

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        return [self.description]

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        return 0.0

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        return []

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, Any]:
        return {}

    def get_trade_profile(self) -> dict[str, Any]:
        return {
            "universe": "由策略自身过滤定义股票池",
            "holding_profile": "由策略自身定义持有节奏",
            "target_weight": 0.2,
        }

    def get_strategy_metadata(self) -> dict[str, Any]:
        return {}

    def get_initial_stop_price(self, hist: pd.DataFrame) -> float | None:
        context = self.get_entry_context(hist)
        if "entry_low" in context:
            return float(context["entry_low"])
        return None

    def get_exit_plan(self) -> list[str]:
        return ["沿用策略卖出信号与默认止损/放飞规则。"]
