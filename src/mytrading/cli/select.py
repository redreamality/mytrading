"""
选股 CLI 模块

提供选股命令行接口。
"""
from __future__ import annotations

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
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
    strategy_alias: str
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


def _get_strategy_alias(strategy: StrategyBase) -> str:
    """Extract Chinese alias from strategy description (e.g. '少妇战法' from '少妇战法：...')."""
    return re.split(r"[：（]", strategy.description, maxsplit=1)[0]


def calculate_profit_loss_ratio(df: pd.DataFrame, trade_date: pd.Timestamp) -> float:
    """计算盈亏比: (90天最高价 - 当前收盘) / (当前收盘 - 30天最低价)"""
    try:
        # 统一日期列为 pd.Timestamp 方便比较
        dates = pd.to_datetime(df["date"])
        ts = pd.Timestamp(trade_date)

        current_mask = dates <= ts
        current_data = df[current_mask]
        if current_data.empty:
            return 0.0
        current_price = float(current_data.iloc[-1]["close"])

        current_dates = dates[current_mask]
        recent_90 = current_data[current_dates >= ts - pd.Timedelta(days=90)]
        if recent_90.empty:
            return 0.0
        max_price_90 = float(recent_90["high"].max())

        recent_30 = current_data[current_dates >= ts - pd.Timedelta(days=30)]
        if recent_30.empty:
            return 0.0
        min_price_30 = float(recent_30["low"].min())

        if current_price <= min_price_30:
            return 0.0
        return (max_price_90 - current_price) / (current_price - min_price_30)
    except Exception:
        return 0.0


def _load_mktcap_map(paths: MarketDataPaths) -> tuple[dict[str, str], dict[str, float]]:
    """Load latest mktcap snapshot → (code→name, code→mktcap_亿元)."""
    files = sorted(paths.mktcap_dir.glob("mktcap_*.csv"))
    if not files:
        return {}, {}
    df = pd.read_csv(files[-1])
    df["code"] = df["code"].astype(str).str.zfill(6)
    names = dict(zip(df["code"], df["name"]))
    caps = {str(c).zfill(6): m / 1e8 for c, m in zip(df["code"], df["mktcap"])}
    return names, caps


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
        strategy_alias=_get_strategy_alias(strategy),
        date=str(select_date.date()),
        picks=picks,
        total_stocks=len(data),
        elapsed_seconds=round(elapsed, 2),
    )


def _consolidate_picks(
    results: list[SelectionResult],
    data: dict[str, pd.DataFrame],
    select_date: pd.Timestamp,
    paths: MarketDataPaths,
) -> list[dict]:
    """Merge picks across strategies; attach name, 盈亏比, market cap; sort descending."""
    stock_strategies: dict[str, list[str]] = {}
    for r in results:
        for code in r.picks:
            stock_strategies.setdefault(code, []).append(r.strategy_alias)
    if not stock_strategies:
        return []

    names, caps = _load_mktcap_map(paths)

    rows: list[dict] = []
    for code, aliases in stock_strategies.items():
        if code not in data:
            continue
        plr = calculate_profit_loss_ratio(data[code], select_date)
        rows.append(
            {
                "股票名称": names.get(code, code),
                "股票代码": code,
                "选择器": "|".join(dict.fromkeys(aliases)),
                "盈亏比": round(plr, 4),
                "市值(亿元)": round(caps.get(code, 0.0), 2),
            }
        )
    rows.sort(key=lambda x: x["盈亏比"], reverse=True)
    return rows


def _save_selection_csv(
    rows: list[dict],
    select_date: pd.Timestamp,
    output_dir: Path,
) -> Path:
    """Save consolidated picks to CSV (utf-8-sig for Excel compatibility)."""
    ensure_dir(output_dir)
    date_str = select_date.strftime("%Y%m%d")
    csv_path = output_dir / f"selection_result_{date_str}.csv"
    df = pd.DataFrame(rows)
    df["股票代码"] = df["股票代码"].astype(str)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    return csv_path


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
) -> tuple[list[SelectionResult], list[dict]]:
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
    tuple[list[SelectionResult], list[dict]]
        (策略结果列表, 合并后的选股汇总行列表)
    """
    # 解析日期
    parsed_date = _parse_date(select_date)
    ts_date = pd.Timestamp(parsed_date)

    # 加载数据
    logger.info(f"Loading kline data from {paths.kline_day_dir}...")
    data = _load_kline_data(paths, adjust=adjust, limit=limit)
    if not data:
        logger.warning("No kline data loaded")
        return [], []
    logger.info(f"Loaded {len(data)} stocks")

    # 加载配置
    config = load_strategies_config(config_path) if use_config else {}

    # 确定要运行的策略
    available = list_strategies()
    if strategies:
        to_run = [s for s in strategies if s in available]
        if not to_run:
            logger.warning(f"No valid strategies specified. Available: {available}")
            return [], []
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
        return [], []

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

    # 合并结果 + 生成 CSV
    consolidated = _consolidate_picks(results, data, ts_date, paths)
    if output_dir and consolidated:
        csv_path = _save_selection_csv(consolidated, ts_date, output_dir)
        logger.info(f"Saved consolidated CSV to {csv_path}")

    return results, consolidated
