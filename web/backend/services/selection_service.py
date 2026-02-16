"""选股业务逻辑服务。

复用 CLI 核心函数 mytrading.cli.select.run_selection() 执行选股。
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from web.backend.schemas.selection import (
    SelectionRunRequest,
    SelectionResultItem,
    StockPick,
    StrategyOption,
)

logger = logging.getLogger(__name__)


def _get_project_root() -> Path:
    """获取项目根目录。"""
    return Path(__file__).resolve().parents[3]


def get_strategy_options() -> list[StrategyOption]:
    """从 configs/strategies.json 读取策略列表。"""
    project_root = _get_project_root()
    config_path = project_root / "configs" / "strategies.json"
    if not config_path.exists():
        return []
    config = json.loads(config_path.read_text(encoding="utf-8"))
    return [
        StrategyOption(
            name=name,
            description=info.get("description", ""),
            enabled=info.get("enabled", False),
        )
        for name, info in config.items()
    ]


def run_selection(request: SelectionRunRequest) -> list[SelectionResultItem]:
    """执行选股，复用 src/mytrading/cli/select.py 核心函数。

    核心函数 run_selection() 已处理：
    - 日期解析（today / YYYY-MM-DD / YYYYMMDD）
    - K 线数据加载
    - 策略实例化（带 configs/strategies.json 参数）
    - ThreadPoolExecutor 并行执行
    - 结果保存到 output/selection/{YYYYMMDD}/ (#27)
    """
    project_root = _get_project_root()

    from mytrading.market_data.paths import MarketDataPaths
    from mytrading.cli.select import run_selection as core_run_selection

    data_root = project_root / "data"
    paths = MarketDataPaths(data_root)
    output_dir = project_root / "output" / "selection"

    results = core_run_selection(
        paths=paths,
        strategies=request.strategies,
        select_date=request.date,
        adjust=request.adjust,
        output_dir=output_dir,
        config_path=project_root / "configs" / "strategies.json",
    )

    items: list[SelectionResultItem] = []
    for r in results:
        stocks = [StockPick(code=code) for code in r.picks]
        items.append(
            SelectionResultItem(
                strategy=r.strategy,
                date=r.date,
                stocks=stocks,
                total_stocks=r.total_stocks,
                elapsed_seconds=round(r.elapsed_seconds, 2),
            )
        )
    return items
