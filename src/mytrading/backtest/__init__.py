"""
回测模块

提供策略回测功能，包括：
- 回测引擎：模拟买卖、持仓管理
- 指标计算：收益率、胜率、最大回撤、夏普比率
- 报告生成：JSON/HTML 格式
- 交易费用：A股真实费用计算
"""
from __future__ import annotations

from mytrading.backtest.engine import (
    BacktestEngine,
    BacktestConfig,
    BacktestResult,
    DailyRecord,
    Position,
    Trade,
)
from mytrading.backtest.metrics import (
    BacktestMetrics,
    compute_metrics,
    calculate_total_return,
    calculate_annualized_return,
    calculate_win_rate,
    calculate_max_drawdown,
    calculate_sharpe_ratio,
    calculate_profit_factor,
)
from mytrading.backtest.report import (
    generate_json_report,
    generate_html_report,
)
from mytrading.backtest.costs import (
    TradingCosts,
    CostCalculator,
)

__all__ = [
    # Engine
    "BacktestEngine",
    "BacktestConfig",
    "BacktestResult",
    "DailyRecord",
    "Position",
    "Trade",
    # Metrics
    "BacktestMetrics",
    "compute_metrics",
    "calculate_total_return",
    "calculate_annualized_return",
    "calculate_win_rate",
    "calculate_max_drawdown",
    "calculate_sharpe_ratio",
    "calculate_profit_factor",
    # Report
    "generate_json_report",
    "generate_html_report",
    # Costs
    "TradingCosts",
    "CostCalculator",
]
