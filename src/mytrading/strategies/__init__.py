"""
选股策略库

提供多种股票选股策略实现。
"""
from __future__ import annotations

from mytrading.strategies.base import StrategyBase
from mytrading.strategies.zhixing_uptrend_gate_wrapper import ZhixingUptrendGatedStrategy
from mytrading.strategies.registry import (
    register,
    get_strategy,
    get_strategy_class,
    get_all_strategies,
    list_strategies,
)

# 导入所有策略以触发注册
from mytrading.strategies.bbi_kdj import BBIKDJStrategy
from mytrading.strategies.bbi_kdj_line_lifecycle import BBIKDJLineLifecycleStrategy
from mytrading.strategies.peak_kdj import PeakKDJStrategy
from mytrading.strategies.bbi_short_long import BBIShortLongStrategy
from mytrading.strategies.breakout_volume import BreakoutVolumeStrategy
from mytrading.strategies.big_bullish import BigBullishStrategy
from mytrading.strategies.signal_overlay import SignalOverlayStrategy
from mytrading.strategies.super_b1 import SuperB1Strategy
from mytrading.strategies.inst_accumulation import InstAccumulationStrategy
from mytrading.strategies.zhixing_blue_factor_strategies import (
    ZhixingB2ParallelStrategy,
    ZhixingB2Strategy,
    ZhixingB3BasicStrategy,
    ZhixingPullTicketStrategy,
)
from mytrading.strategies.zhixing_b2_three_quarter_exit import ZhixingB2ThreeQuarterExitStrategy
from mytrading.strategies.zhixing_b2_structure_strategies import (
    ZhixingB2DisasterRebuildStrategy,
    ZhixingB2EagerMoveStrategy,
)
from mytrading.strategies.zhixing_b2_quality_strategies import (
    ZhixingB2EagerActiveMarketStrategy,
    ZhixingB2EagerDouble30ActiveStrategy,
    ZhixingB2EagerDouble30Strategy,
    ZhixingB2QualitySuiteStrategy,
)
from mytrading.strategies.zhixing_brick_turn import ZhixingBrickTurnStrategy
from mytrading.strategies.zhixing_first_yellow_pullback import ZhixingFirstYellowPullbackStrategy
from mytrading.strategies.zhixing_key_k import ZhixingB2KeyKStrategy, ZhixingKeyKBreakoutStrategy

__all__ = [
    # Base
    "StrategyBase",
    "ZhixingUptrendGatedStrategy",
    # Registry
    "register",
    "get_strategy",
    "get_strategy_class",
    "get_all_strategies",
    "list_strategies",
    # Strategies
    "BBIKDJStrategy",
    "BBIKDJLineLifecycleStrategy",
    "PeakKDJStrategy",
    "BBIShortLongStrategy",
    "BreakoutVolumeStrategy",
    "BigBullishStrategy",
    "SignalOverlayStrategy",
    "SuperB1Strategy",
    "InstAccumulationStrategy",
    "ZhixingB2ParallelStrategy",
    "ZhixingB2Strategy",
    "ZhixingB2DisasterRebuildStrategy",
    "ZhixingB2EagerMoveStrategy",
    "ZhixingB2EagerActiveMarketStrategy",
    "ZhixingB2EagerDouble30ActiveStrategy",
    "ZhixingB2EagerDouble30Strategy",
    "ZhixingB2QualitySuiteStrategy",
    "ZhixingB2ThreeQuarterExitStrategy",
    "ZhixingB3BasicStrategy",
    "ZhixingPullTicketStrategy",
    "ZhixingBrickTurnStrategy",
    "ZhixingFirstYellowPullbackStrategy",
    "ZhixingB2KeyKStrategy",
    "ZhixingKeyKBreakoutStrategy",
]
