"""回测引擎初始化辅助：日期解析、Portfolio 工厂、空结果构造。

从 engine.py 抽出以保持主文件 ≤200 行。无状态纯函数。
"""
from __future__ import annotations

from datetime import date, datetime

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.metrics import BacktestMetrics
from mytrading.backtest.models import BacktestConfig, BacktestResult
from mytrading.backtest.research_mode import risk_config_max_positions
from mytrading.portfolio import Portfolio, RiskConfig, RiskManager
from mytrading.position import KellyPositionSizer


def parse_date(date_str: str) -> date:
    """解析 YYYY-MM-DD / YYYYMMDD / 'today'。"""
    if date_str.lower() == "today":
        return date.today()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date format: {date_str}")


def make_portfolio(
    config: BacktestConfig,
    cost_calculator: CostCalculator,
    position_sizer: KellyPositionSizer,
) -> Portfolio:
    risk_config = config.risk_config or RiskConfig(
        max_positions=risk_config_max_positions(config),
        max_position_weight=config.position_size,
    )
    return Portfolio(
        initial_cash=config.initial_capital,
        cost_calculator=cost_calculator,
        risk_manager=RiskManager(config=risk_config, position_sizer=position_sizer),
    )


def empty_result(
    name: str, start: str, end: str, config: BacktestConfig,
) -> BacktestResult:
    return BacktestResult(
        strategy_name=name, start_date=start, end_date=end,
        config=config,
        metrics=BacktestMetrics(
            total_return=0.0, annualized_return=0.0, win_rate=0.0,
            max_drawdown=0.0, sharpe_ratio=0.0, total_trades=0,
            winning_trades=0, losing_trades=0,
            avg_return_per_trade=0.0, avg_holding_days=0.0, profit_factor=0.0,
        ),
        trades=[], equity_curve=[],
    )
