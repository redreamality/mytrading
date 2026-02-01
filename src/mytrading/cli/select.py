"""
选股 CLI 模块

提供选股命令行接口。
"""
from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df
from mytrading.strategies import get_strategy, list_strategies, StrategyBase
from mytrading.config import load_strategies_config, get_enabled_strategies


logger = logging.getLogger(__name__)


@dataclass
class SelectionResult:
    """选股结果"""
    strategy: str
    date: str
    picks: list[str]
    total_stocks: int
    elapsed_seconds: float


def _parse_date(date_str: str) -> date:
    """解析日期字符串"""
    if date_str.lower() == "today":
        return date.today()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date format: {date_str}")


def _load_kline_data(
    paths: MarketDataPaths,
    adjust: str = "qfq",
    limit: int | None = None,
) -> dict[str, pd.DataFrame]:
    """
    加载 K 线数据

    Parameters
    ----------
    paths : MarketDataPaths
        数据路径管理器
    adjust : str
        复权类型
    limit : int | None
        限制加载的股票数量

    Returns
    -------
    dict[str, pd.DataFrame]
        股票代码到 K 线数据的映射
    """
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


def _run_strategy(
    strategy: StrategyBase,
    select_date: pd.Timestamp,
    data: dict[str, pd.DataFrame],
) -> SelectionResult:
    """
    运行单个策略

    Parameters
    ----------
    strategy : StrategyBase
        策略实例
    select_date : pd.Timestamp
        选股日期
    data : dict[str, pd.DataFrame]
        K 线数据

    Returns
    -------
    SelectionResult
        选股结果
    """
    import time
    start = time.time()
    picks = strategy.select(select_date, data)
    elapsed = time.time() - start

    return SelectionResult(
        strategy=strategy.name,
        date=str(select_date.date()),
        picks=picks,
        total_stocks=len(data),
        elapsed_seconds=round(elapsed, 2),
    )


def run_selection(
    *,
    paths: MarketDataPaths,
    strategies: list[str] | None = None,
    select_date: str = "today",
    adjust: str = "qfq",
    output_dir: Path | None = None,
    workers: int = 4,
    limit: int | None = None,
    strategy_params: dict[str, dict] | None = None,
    config_path: Path | None = None,
    use_config: bool = True,
) -> list[SelectionResult]:
    """
    运行选股

    Parameters
    ----------
    paths : MarketDataPaths
        数据路径管理器
    strategies : list[str] | None
        要运行的策略列表，None 表示运行配置文件中启用的策略
    select_date : str
        选股日期
    adjust : str
        复权类型
    output_dir : Path | None
        输出目录
    workers : int
        并行工作线程数
    limit : int | None
        限制加载的股票数量
    strategy_params : dict[str, dict] | None
        策略参数覆盖
    config_path : Path | None
        策略配置文件路径
    use_config : bool
        是否使用配置文件中的参数

    Returns
    -------
    list[SelectionResult]
        选股结果列表
    """
    # 解析日期
    parsed_date = _parse_date(select_date)
    ts_date = pd.Timestamp(parsed_date)

    # 加载数据
    logger.info(f"Loading kline data from {paths.kline_day_dir}...")
    data = _load_kline_data(paths, adjust=adjust, limit=limit)
    if not data:
        logger.warning("No kline data loaded")
        return []
    logger.info(f"Loaded {len(data)} stocks")

    # 加载配置
    config = load_strategies_config(config_path) if use_config else {}

    # 确定要运行的策略
    available = list_strategies()
    if strategies:
        to_run = [s for s in strategies if s in available]
        if not to_run:
            logger.warning(f"No valid strategies specified. Available: {available}")
            return []
    else:
        # 使用配置文件中启用的策略，或所有可用策略
        if use_config and config:
            to_run = [s for s in available if config.get(s, {}).get("enabled", True)]
        else:
            to_run = available

    # 创建策略实例
    strategy_params = strategy_params or {}
    strategy_instances = []
    for name in to_run:
        # 合并配置文件参数和覆盖参数
        config_params = config.get(name, {}).get("params", {}) if use_config else {}
        params = {**config_params, **strategy_params.get(name, {})}
        try:
            strategy_instances.append(get_strategy(name, **params))
        except Exception as e:
            logger.warning(f"Failed to create strategy {name}: {e}")

    if not strategy_instances:
        logger.warning("No strategies to run")
        return []

    # 并行运行策略
    results: list[SelectionResult] = []
    logger.info(f"Running {len(strategy_instances)} strategies on date {parsed_date}...")

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_run_strategy, s, ts_date, data): s.name
            for s in strategy_instances
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                result = future.result()
                results.append(result)
                logger.info(f"  {name}: {len(result.picks)} picks in {result.elapsed_seconds}s")
            except Exception as e:
                logger.error(f"  {name}: FAILED - {e}")

    # 保存结果
    if output_dir:
        date_str = parsed_date.strftime("%Y%m%d")
        out_path = output_dir / date_str
        ensure_dir(out_path)

        for result in results:
            result_file = out_path / f"{result.strategy}.json"
            result_file.write_text(
                json.dumps(
                    {
                        "strategy": result.strategy,
                        "date": result.date,
                        "picks": result.picks,
                        "total_stocks": result.total_stocks,
                        "elapsed_seconds": result.elapsed_seconds,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            logger.info(f"Saved {result.strategy} results to {result_file}")

        # 汇总文件
        summary_file = out_path / "summary.json"
        summary = {
            "date": str(parsed_date),
            "total_stocks": len(data),
            "strategies": {
                r.strategy: {
                    "picks_count": len(r.picks),
                    "elapsed_seconds": r.elapsed_seconds,
                }
                for r in results
            },
        }
        summary_file.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info(f"Saved summary to {summary_file}")

    return results
