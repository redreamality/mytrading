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
        """
        初始化选股器

        Parameters
        ----------
        **params
            策略参数
        """
        self.params = params
        self.logger = logging.getLogger(self.__class__.__name__)
        self._validate_params()

    @abstractmethod
    def _validate_params(self) -> None:
        """
        验证策略参数

        Raises
        ------
        ValueError
            参数无效时抛出
        """
        pass

    @abstractmethod
    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        """
        单支股票过滤逻辑

        Parameters
        ----------
        hist : pd.DataFrame
            股票历史 K 线数据

        Returns
        -------
        bool
            是否通过过滤条件
        """
        pass

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        """
        准备历史数据（可被子类覆盖）

        Parameters
        ----------
        hist : pd.DataFrame
            原始历史数据

        Returns
        -------
        pd.DataFrame
            处理后的历史数据
        """
        return hist

    def _get_required_history_length(self) -> int:
        """
        获取所需的历史数据长度

        Returns
        -------
        int
            所需的最小数据长度
        """
        return getattr(self, "max_window", 60) + 20

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        """
        预计算所有股票在所有交易日的信号（可选优化）

        子类可覆盖此方法，一次性计算所有指标并返回信号表，
        避免逐日重复计算。返回 None 表示不支持预计算，
        引擎将 fallback 到逐日 select()。

        Parameters
        ----------
        data : dict[str, pd.DataFrame]
            股票代码到 K 线数据的映射
        trading_days : list[date]
            回测期间的交易日列表

        Returns
        -------
        dict[str, list[date]] | None
            股票代码到触发信号日期列表的映射，None 表示不支持预计算
        """
        return None

    def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        """
        批量选股

        Parameters
        ----------
        date : pd.Timestamp
            选股日期
        data : dict[str, pd.DataFrame]
            股票代码到 K 线数据的映射

        Returns
        -------
        list[str]
            选中的股票代码列表
        """
        picks: list[str] = []
        date_cmp = date.date() if hasattr(date, "date") else date
        for code, df in data.items():
            # 兼容 datetime.date 和 pd.Timestamp 两种日期格式
            if df["date"].dtype == "object":
                sample = df["date"].dropna().iloc[0] if df["date"].notna().any() else None
                if isinstance(sample, str):
                    converted = pd.to_datetime(df["date"], errors="coerce")
                    hist = df[converted <= pd.Timestamp(date)]
                else:
                    hist = df[df["date"] <= date_cmp]
            else:
                hist = df[df["date"] <= pd.Timestamp(date)]
            if hist.empty:
                continue
            hist = self._prepare_history(hist)
            try:
                if self._passes_filters(hist):
                    picks.append(code)
            except Exception as e:
                self.logger.debug(f"Stock {code} filtered out due to: {e}")
        return picks

    def select_single(self, hist: pd.DataFrame) -> bool:
        """
        单支股票选股（便捷方法）

        Parameters
        ----------
        hist : pd.DataFrame
            股票历史 K 线数据

        Returns
        -------
        bool
            是否选中
        """
        if hist.empty:
            return False
        hist = self._prepare_history(hist)
        try:
            return self._passes_filters(hist)
        except Exception as e:
            self.logger.debug(f"Stock filtered out due to: {e}")
            return False

    def get_stop_loss(self) -> StopLossCondition | None:
        """
        返回策略的止损条件（可被子类覆盖）

        Returns
        -------
        StopLossCondition | None
            止损条件，默认启用全量止损组合
        """
        from mytrading.stoploss import build_all_stop_loss

        return build_all_stop_loss()

    def get_profit_runner(self) -> StopLossCondition | None:
        """
        返回策略的放飞（让利润奔跑）条件（可被子类覆盖）

        Returns
        -------
        StopLossCondition | None
            放飞条件，None 表示不启用
        """
        from mytrading.stoploss import TrailingStopLoss

        return TrailingStopLoss(activate_profit=0.06, pullback_pct=0.03, use_close=True)

    def get_sell_signal(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str] | tuple[bool, str, float]:
        """
        返回策略级卖出信号（可被子类覆盖）

        Returns
        -------
        tuple[bool, str] | tuple[bool, str, float]
            (是否卖出, 原因) 或 (是否卖出, 原因, 卖出比例)
            卖出比例取值 (0, 1]，例如 0.5 表示减半仓。
        """
        return False, ""

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        """
        返回买入时的上下文信息（用于止损计算）

        子类可覆盖此方法提供止损所需的额外信息

        Parameters
        ----------
        hist : pd.DataFrame
            买入时的历史 K 线数据

        Returns
        -------
        dict
            上下文信息，如 B1 最低价
        """
        return {
            "entry_low": float(hist["low"].iloc[-1]),
            "entry_open": float(hist["open"].iloc[-1]),
        }
