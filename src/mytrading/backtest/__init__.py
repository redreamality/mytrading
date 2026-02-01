"""
回测模块

提供策略回测功能，包括：
- 回测引擎：模拟买卖、持仓管理
- 指标计算：收益率、胜率、最大回撤、夏普比率
- 报告生成：JSON/HTML 格式
"""
from __future__ import annotations

from mytrading.backtest.engine import (
    BacktestEngine,
    BacktestConfig,
    BacktestResult,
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

__all__ = [
    # Engine
    "BacktestEngine",
    "BacktestConfig",
    "BacktestResult",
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
]
