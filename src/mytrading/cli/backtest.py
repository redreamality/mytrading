"""
回测 CLI 模块

提供回测命令行接口。
"""
from __future__ import annotations

import logging
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from mytrading.backtest import (
    BacktestEngine,
    BacktestConfig,
    BacktestResult,
    generate_json_report,
    generate_html_report,
)
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df
from mytrading.strategies import get_strategy


logger = logging.getLogger(__name__)


def _load_kline_data(
    paths: MarketDataPaths,
    adjust: str = "qfq",
    limit: int | None = None,
) -> dict[str, pd.DataFrame]:
    """加载 K 线数据"""
    kline_dir = paths.kline_day_dir / adjust
    if not kline_dir.exists():
        logger.warning(f"Kline directory not found: {kline_dir}")
        return {}

    data: dict[str, pd.DataFrame] = {}
    csv_files = list(kline_dir.glob("*.csv"))

    if limit and limit > 0:
        csv_files = csv_files[:limit]

    for csv_path in csv_files:
        code = csv_path.stem
        try:
            df = pd.read_csv(csv_path)
            df = standardize_kline_df(df)
            data[code] = df
        except Exception as e:
            logger.debug(f"Failed to load {code}: {e}")
            continue

    return data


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
    strategy_params: dict | None = None,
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
    strategy_params : dict | None
        策略参数

    Returns
    -------
    BacktestResult
        回测结果
    """
    # 加载数据
    logger.info(f"Loading kline data from {paths.kline_day_dir}...")
    data = _load_kline_data(paths, adjust=adjust, limit=limit)
    if not data:
        raise ValueError("No kline data loaded")
    logger.info(f"Loaded {len(data)} stocks")

    # 创建策略
    strategy_params = strategy_params or {}
    strategy = get_strategy(strategy_name, **strategy_params)
    logger.info(f"Using strategy: {strategy_name}")

    # 创建回测配置
    config = BacktestConfig(
        initial_capital=initial_capital,
        max_positions=max_positions,
        position_size=position_size,
        holding_days=holding_days,
        stop_loss=stop_loss,
        take_profit=take_profit,
    )

    # 运行回测
    engine = BacktestEngine(config)
    logger.info(f"Running backtest from {start_date} to {end_date}...")
    result = engine.run(strategy, data, start_date, end_date)

    # 保存报告
    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)

        # JSON 报告
        json_path = output_dir / f"{strategy_name}_{start_date}_{end_date}.json"
        generate_json_report(
            metrics=result.metrics,
            strategy_name=strategy_name,
            start_date=start_date,
            end_date=end_date,
            trades=[t.to_dict() for t in result.trades],
            output_path=json_path,
        )
        logger.info(f"Saved JSON report to {json_path}")

        # HTML 报告
        html_path = output_dir / f"{strategy_name}_{start_date}_{end_date}.html"
        generate_html_report(
            metrics=result.metrics,
            strategy_name=strategy_name,
            start_date=start_date,
            end_date=end_date,
            trades=[t.to_dict() for t in result.trades],
            equity_curve=result.equity_curve,
            output_path=html_path,
        )
        logger.info(f"Saved HTML report to {html_path}")

    return result
