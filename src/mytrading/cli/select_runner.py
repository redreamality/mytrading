"""选股执行器 — 编排策略运行、结果合并和输出。"""
from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import list_strategies
from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.cli.select import (
    SelectionResult,
    _parse_date,
    _run_strategy,
    _consolidate_picks,
    _save_selection_csv,
)


logger = logging.getLogger(__name__)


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
    """运行选股。"""
    parsed_date = _parse_date(select_date)
    ts_date = pd.Timestamp(parsed_date)

    logger.info(f"Loading kline data from {paths.kline_day_dir}...")
    data = load_kline_data(paths, adjust=adjust, limit=limit)
    if not data:
        logger.warning("No kline data loaded")
        return [], []
    logger.info(f"Loaded {len(data)} stocks")

    config = load_strategies_config(config_path) if use_config else {}

    available = list_strategies()
    if strategies:
        to_run = [s for s in strategies if s in available]
        if not to_run:
            logger.warning(f"No valid strategies specified. Available: {available}")
            return [], []
    else:
        if use_config and config:
            to_run = [s for s in available if config.get(s, {}).get("enabled", True)]
        else:
            to_run = available

    strategy_params = strategy_params or {}
    strategy_instances = []
    for name in to_run:
        config_params = config.get(name, {}).get("params", {}) if use_config else {}
        params = {**config_params, **strategy_params.get(name, {})}
        try:
            definition = config.get(name, {}) if use_config else {"params": params}
            strategy_instances.append(
                create_strategy_from_definition(
                    name,
                    {**definition, "params": params},
                    paths=paths,
                )
            )
        except Exception as e:
            logger.warning(f"Failed to create strategy {name}: {e}")

    if not strategy_instances:
        logger.warning("No strategies to run")
        return [], []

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

    if output_dir:
        _save_strategy_results(results, parsed_date, output_dir, data)

    consolidated = _consolidate_picks(results, data, ts_date, paths)
    if output_dir and consolidated:
        csv_path = _save_selection_csv(consolidated, ts_date, output_dir)
        logger.info(f"Saved consolidated CSV to {csv_path}")

    return results, consolidated


def _save_strategy_results(
    results: list[SelectionResult],
    parsed_date,
    output_dir: Path,
    data: dict,
) -> None:
    """Save individual strategy results and summary to disk."""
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
                    "stop_prices": result.stop_prices,
                    "total_stocks": result.total_stocks,
                    "elapsed_seconds": result.elapsed_seconds,
                    "metadata": result.metadata,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        logger.info(f"Saved {result.strategy} results to {result_file}")

    summary_file = out_path / "summary.json"
    summary = {
        "date": str(parsed_date),
        "total_stocks": len(data),
        "strategies": {
            r.strategy: {
                "picks_count": len(r.picks),
                "elapsed_seconds": r.elapsed_seconds,
                "metadata": r.metadata,
            }
            for r in results
        },
    }
    summary_file.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info(f"Saved summary to {summary_file}")
