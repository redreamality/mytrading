"""选股业务逻辑服务。

复用 CLI 核心函数 mytrading.cli.select.run_selection() 执行选股。

Feature #35: _enrich_stock_picks() 为选股结果填充股票信息。
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from web.backend.schemas.selection import (
    SelectionDetailResponse,
    SelectionHistoryItem,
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


def _adjust_to_trading_day(date_str: str) -> tuple[str, str | None]:
    """将非交易日回退到最近的交易日（周末 → 周五）。

    返回 (调整后日期, 原始日期如果发生了调整否则 None)。
    """
    if date_str.lower() == "today":
        return date_str, None

    # 尝试解析日期
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            dt = datetime.strptime(date_str, fmt)
            break
        except ValueError:
            continue
    else:
        # 无法解析，原样返回
        return date_str, None

    weekday = dt.weekday()  # 0=Monday ... 6=Sunday
    if weekday == 5:  # 周六 → 回退 1 天
        adjusted = dt - timedelta(days=1)
    elif weekday == 6:  # 周日 → 回退 2 天
        adjusted = dt - timedelta(days=2)
    else:
        return date_str, None

    # 保持原始格式
    adjusted_str = adjusted.strftime(fmt)
    return adjusted_str, date_str


def _enrich_stock_picks(
    picks: list[str],
    date_str: str,
    adjust: str = "qfq",
) -> list[StockPick]:
    """为选股结果填充股票信息（收盘价、涨跌幅）。

    Feature #35: 每只股票显示代码、名称、当日收盘价、涨跌幅。

    Parameters
    ----------
    picks : list[str]
        股票代码列表
    date_str : str
        选股日期（可能是 'today' 或日期字符串）
    adjust : str
        复权方式

    Returns
    -------
    list[StockPick]
        填充了信息的 StockPick 列表
    """
    project_root = _get_project_root()
    enriched: list[StockPick] = []

    for code in picks:
        try:
            csv_path = (
                project_root / "data" / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
            )
            if not csv_path.exists():
                enriched.append(StockPick(code=code))
                continue

            df = pd.read_csv(csv_path)
            if df.empty or len(df) < 2:
                enriched.append(StockPick(code=code))
                continue

            # 取最后一行作为选股日数据
            last_row = df.iloc[-1]
            prev_row = df.iloc[-2]

            close_val = float(last_row["close"])
            prev_close = float(prev_row["close"])

            # 计算涨跌幅
            change_pct: float | None = None
            if prev_close != 0:
                change_pct = round((close_val - prev_close) / prev_close * 100, 2)

            enriched.append(
                StockPick(
                    code=code,
                    name="",  # 后续迭代从 mktcap 快照获取
                    close=round(close_val, 2),
                    change_pct=change_pct,
                )
            )
        except Exception:
            logger.warning("填充股票信息失败: %s", code, exc_info=True)
            enriched.append(StockPick(code=code))

    return enriched


def cleanup_old_results(output_dir: Path | None = None, max_age_days: int = 90) -> int:
    """清理超过 max_age_days 天的旧选股结果文件。

    基于文件路径中的日期目录（YYYYMMDD）判断年龄。
    如果目录名非日期格式，回退到 mtime 判断。
    返回删除的文件数。
    """
    if output_dir is None:
        output_dir = _get_project_root() / "output" / "selection"

    if not output_dir.exists():
        return 0

    cutoff_date = (datetime.now() - timedelta(days=max_age_days)).date()
    deleted = 0

    for json_file in output_dir.rglob("*.json"):
        try:
            # 尝试从父目录名解析日期（格式: YYYYMMDD）
            parent_name = json_file.parent.name
            try:
                file_date = datetime.strptime(parent_name, "%Y%m%d").date()
            except ValueError:
                # 目录名非日期格式，回退到 mtime 判断
                cutoff_ts = time.time() - max_age_days * 86400
                if json_file.stat().st_mtime < cutoff_ts:
                    json_file.unlink()
                    deleted += 1
                    logger.info("清理旧文件(mtime): %s", json_file)
                continue

            if file_date < cutoff_date:
                json_file.unlink()
                deleted += 1
                logger.info("清理旧文件: %s (日期: %s)", json_file, parent_name)
        except OSError as e:
            logger.warning("清理文件失败: %s, %s", json_file, e)

    # 清理空目录
    for dirpath in sorted(output_dir.rglob("*"), reverse=True):
        if dirpath.is_dir():
            try:
                dirpath.rmdir()  # 仅在空目录时成功
            except OSError:
                pass

    return deleted


def run_selection(
    request: SelectionRunRequest,
) -> tuple[list[SelectionResultItem], bool, str | None, str | None]:
    """执行选股，复用 src/mytrading/cli/select.py 核心函数。

    核心函数 run_selection() 已处理：
    - 日期解析（today / YYYY-MM-DD / YYYYMMDD）
    - K 线数据加载
    - 策略实例化（带 configs/strategies.json 参数）
    - ThreadPoolExecutor 并行执行
    - 结果保存到 output/selection/{YYYYMMDD}/ (#27)

    返回 (items, date_adjusted, original_date, adjusted_date)。
    """
    project_root = _get_project_root()

    from mytrading.market_data.paths import MarketDataPaths
    from mytrading.cli.select import run_selection as core_run_selection

    # Feature #29: 非交易日回退
    adjusted_date_str, original_date = _adjust_to_trading_day(request.date)
    date_adjusted = original_date is not None

    data_root = project_root / "data"
    paths = MarketDataPaths(data_root)
    output_dir = project_root / "output" / "selection"

    results = core_run_selection(
        paths=paths,
        strategies=request.strategies,
        select_date=adjusted_date_str,
        adjust=request.adjust,
        output_dir=output_dir,
        config_path=project_root / "configs" / "strategies.json",
    )

    items: list[SelectionResultItem] = []
    for r in results:
        # Feature #35: 填充股票收盘价和涨跌幅
        stocks = _enrich_stock_picks(r.picks, adjusted_date_str, request.adjust)
        items.append(
            SelectionResultItem(
                strategy=r.strategy,
                date=r.date,
                stocks=stocks,
                total_stocks=r.total_stocks,
                elapsed_seconds=round(r.elapsed_seconds, 2),
            )
        )

    # Feature #28: 90 天自动清理
    try:
        deleted = cleanup_old_results(output_dir)
        if deleted > 0:
            logger.info("自动清理了 %d 个旧选股结果文件", deleted)
    except Exception:
        logger.exception("自动清理旧文件时出错")

    return items, date_adjusted, original_date, adjusted_date_str if date_adjusted else None


def get_selection_history() -> list[SelectionHistoryItem]:
    """扫描 output/selection/ 获取选股历史列表。"""
    output_dir = _get_project_root() / "output" / "selection"
    if not output_dir.exists():
        return []

    items: list[SelectionHistoryItem] = []
    for json_file in output_dir.rglob("*.json"):
        if json_file.name == "summary.json":
            continue
        try:
            data = json.loads(json_file.read_text(encoding="utf-8"))
            # id 格式: {date_dir}/{strategy} (去掉 .json)
            rel = json_file.relative_to(output_dir)
            item_id = str(rel.with_suffix("")).replace("\\", "/")
            # 从路径提取 date_dir
            date_dir = rel.parts[0] if len(rel.parts) > 1 else ""
            strategy = json_file.stem

            stock_count = len(data.get("picks", []))
            elapsed = data.get("elapsed_seconds")
            created_at = datetime.fromtimestamp(
                json_file.stat().st_mtime
            ).strftime("%Y-%m-%d %H:%M:%S")

            items.append(
                SelectionHistoryItem(
                    id=item_id,
                    strategy=strategy,
                    date=data.get("date", date_dir),
                    stock_count=stock_count,
                    elapsed_seconds=elapsed,
                    created_at=created_at,
                )
            )
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("读取选股历史文件失败: %s, %s", json_file, e)

    # 按日期降序排列
    items.sort(key=lambda x: x.date, reverse=True)
    return items


def get_selection_detail(item_id: str) -> SelectionDetailResponse | None:
    """读取某次选股的完整详细结果。"""
    output_dir = _get_project_root() / "output" / "selection"
    json_path = output_dir / f"{item_id}.json"

    if not json_path.exists():
        return None

    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        return SelectionDetailResponse(
            strategy=data.get("strategy", ""),
            date=data.get("date", ""),
            picks=data.get("picks", []),
            total_stocks=data.get("total_stocks", 0),
            elapsed_seconds=data.get("elapsed_seconds", 0.0),
        )
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("读取选股详情失败: %s, %s", json_path, e)
        return None
