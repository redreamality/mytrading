"""
凯利公式仓位计算模块
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Sequence

if TYPE_CHECKING:
    pass


@dataclass
class KellyConfig:
    """凯利公式配置"""

    max_position: float = 0.25  # 单只最大仓位
    min_position: float = 0.05  # 单只最小仓位
    kelly_fraction: float = 0.5  # 凯利系数折扣（半凯利）
    default_position: float = 0.1  # 无历史数据时的默认仓位
    min_trades: int = 10  # 计算凯利所需的最小交易次数


class KellyPositionSizer:
    """凯利公式仓位计算器"""

    def __init__(self, config: KellyConfig | None = None) -> None:
        self.config = config or KellyConfig()

    def calculate(self, win_rate: float, profit_loss_ratio: float) -> float:
        """
        计算凯利仓位

        f* = (bp - q) / b
        - b = profit_loss_ratio (盈亏比)
        - p = win_rate (胜率)
        - q = 1 - p

        Parameters
        ----------
        win_rate : float
            胜率 (0-1)
        profit_loss_ratio : float
            盈亏比（平均盈利 / 平均亏损）

        Returns
        -------
        float
            建议仓位比例
        """
        if win_rate <= 0 or profit_loss_ratio <= 0:
            return self.config.default_position

        b = profit_loss_ratio
        p = win_rate
        q = 1 - p

        kelly = (b * p - q) / b

        # 凯利值为负表示不应该下注
        if kelly <= 0:
            return self.config.min_position

        # 应用折扣和限制
        kelly *= self.config.kelly_fraction
        kelly = max(self.config.min_position, min(self.config.max_position, kelly))

        return kelly

    def calculate_from_returns(self, returns: Sequence[float]) -> float:
        """
        从历史收益率序列计算仓位

        Parameters
        ----------
        returns : Sequence[float]
            历史交易收益率序列

        Returns
        -------
        float
            建议仓位比例
        """
        if len(returns) < self.config.min_trades:
            return self.config.default_position

        wins = [r for r in returns if r > 0]
        losses = [abs(r) for r in returns if r < 0]

        if not wins or not losses:
            return self.config.default_position

        win_rate = len(wins) / len(returns)
        avg_win = sum(wins) / len(wins)
        avg_loss = sum(losses) / len(losses)
        profit_loss_ratio = avg_win / avg_loss

        return self.calculate(win_rate, profit_loss_ratio)
