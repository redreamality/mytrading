"""
回测 CLI 模块

提供回测命令行接口。
"""
from __future__ import annotations

import logging
from pathlib import Path

from mytrading.backtest import (
    BacktestEngine,
    BacktestConfig,
    BacktestResult,
    generate_json_report,
    generate_html_report,
)
from mytrading.config import load_strategies_config, create_strategy_from_definition
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy
from mytrading.strategies.signal_overlay import SignalOverlayStrategy


logger = logging.getLogger(__name__)


def run_backtest(
    *,
    paths: MarketDataPaths,
    strategy_name: str,
    start_date: str,
    end_date: str,
    adjust: str = "qfq",
    output_dir: Path | None = None,
    limit: int | None = None,
    initial_capital: float = 100000.0,
    max_positions: int = 5,
    position_size: float = 0.2,
    holding_days: int = 5,
    stop_loss: float | None = None,
    take_profit: float | None = None,
    research_signal_mode: bool = False,
    strategy_params: dict | None = None,
    confirm_signals: str = "",
    confirm_lookback_days: int = 0,
) -> BacktestResult:
    """
    运行回测

    Parameters
    ----------
    paths : MarketDataPaths
        数据路径管理器
    strategy_name : str
        策略名称
    start_date : str
        回测开始日期
    end_date : str
        回测结束日期
    adjust : str
        复权类型
    output_dir : Path | None
        输出目录
    limit : int | None
        限制加载的股票数量
    initial_capital : float
        初始资金
    max_positions : int
        最大持仓数
    position_size : float
        单只股票仓位比例
    holding_days : int
        默认持仓天数
    stop_loss : float | None
        止损比例
    take_profit : float | None
        止盈比例
    research_signal_mode : bool
        信号研究模式：不限制持仓数，不因现金不足跳过信号
    strategy_params : dict | None
        策略参数

    Returns
    -------
    BacktestResult
        回测结果
    """
    # 加载数据
    logger.info(f"Loading kline data from {paths.kline_day_dir}...")
    data = load_kline_data(paths, adjust=adjust, limit=limit)
    if not data:
        raise ValueError("No kline data loaded")
    logger.info(f"Loaded {len(data)} stocks")

    # 创建策略
    strategy = _build_strategy(
        strategy_name,
        strategy_params or {},
        paths=paths,
        confirm_signals=confirm_signals,
        confirm_lookback_days=confirm_lookback_days,
    )
    logger.info(f"Using strategy: {strategy.name}")

    # 创建回测配置
    config = BacktestConfig(
        initial_capital=initial_capital,
        max_positions=max_positions,
        position_size=position_size,
        holding_days=holding_days,
        stop_loss=stop_loss,
        take_profit=take_profit,
        research_signal_mode=research_signal_mode,
    )

    # 运行回测
    engine = BacktestEngine(config)
    logger.info(f"Running backtest from {start_date} to {end_date}...")
    result = engine.run(strategy, data, start_date, end_date)

    # 保存报告
    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)

        # JSON 报告
        report_name = result.strategy_name
        json_path = output_dir / f"{report_name}_{start_date}_{end_date}.json"
        generate_json_report(
            metrics=result.metrics,
            strategy_name=report_name,
            start_date=start_date,
            end_date=end_date,
            trades=[t.to_dict() for t in result.trades],
            output_path=json_path,
            equity_curve=result.equity_curve,
            metadata=strategy.get_strategy_metadata(),
        )
        logger.info(f"Saved JSON report to {json_path}")

        # HTML 报告
        html_path = output_dir / f"{report_name}_{start_date}_{end_date}.html"
        generate_html_report(
            metrics=result.metrics,
            strategy_name=report_name,
            start_date=start_date,
            end_date=end_date,
            trades=[t.to_dict() for t in result.trades],
            equity_curve=result.equity_curve,
            output_path=html_path,
        )
        logger.info(f"Saved HTML report to {html_path}")

    return result


def _build_strategy(
    strategy_name: str,
    strategy_params: dict,
    *,
    paths: MarketDataPaths,
    confirm_signals: str,
    confirm_lookback_days: int,
):
    config = load_strategies_config()
    base = create_strategy_from_definition(
        strategy_name,
        config.get(strategy_name, {}),
        paths=paths,
        override_params=strategy_params,
    )
    names = [item.strip() for item in confirm_signals.split(",") if item.strip()]
    if not names:
        return base
    overlays = [get_strategy(name) for name in names]
    return SignalOverlayStrategy(base, overlays, lookback_days=confirm_lookback_days)
