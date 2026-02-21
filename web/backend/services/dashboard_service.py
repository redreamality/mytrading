# ABOUTME: 仪表板数据聚合服务，收集数据状态、策略信息和最近结果摘要（Feature #14-#17, #127）
"""Dashboard 数据聚合服务。

负责从文件系统收集数据状态、策略信息和最近结果摘要。
提供以下核心功能：

- 读取/扫描 data/ 目录下各类数据（kline、index、financial 等）的同步状态
- 从 configs/strategies.json 加载策略配置信息
- 从 output/ 目录获取最近的选股和回测结果摘要
- 数据过期检查（超过 2 个交易日未更新）
- 数据状态缓存（data/meta/data_status.json）管理
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime
from pathlib import Path

from web.backend.schemas.dashboard import (
    DashboardOverviewResponse,
    DataTypeStatus,
    LatestBacktestSummary,
    LatestSelectionSummary,
    StrategyInfo,
)

logger = logging.getLogger(__name__)


def _get_project_root() -> Path:
    """获取项目根目录（web/backend/services/ 向上 3 级）。"""
    return Path(__file__).parent.parent.parent.parent


def _extract_last_date(file: Path) -> str | None:
    """从单个 CSV 文件最后一行提取日期。"""
    try:
        text = file.read_text(encoding="utf-8").strip()
        if not text:
            return None
        last_line = text.split("\n")[-1]
        first_field = last_line.split(",")[0].strip()

        if len(first_field) == 10 and "-" in first_field:
            datetime.strptime(first_field, "%Y-%m-%d")
            return first_field
        if len(first_field) == 8 and first_field.isdigit():
            dt = datetime.strptime(first_field, "%Y%m%d")
            return dt.strftime("%Y-%m-%d")
    except Exception:
        pass
    return None


def _get_latest_date_from_csvs(csv_files: list[Path]) -> str | None:
    """从 CSV 文件列表中提取最新日期。

    跨步抽样最多 30 个文件（均匀分布），返回其中最大的日期。
    """
    if not csv_files:
        return None

    try:
        n = len(csv_files)
        sample_size = min(n, 30)
        step = max(1, n // sample_size)
        candidates = csv_files[::step][:sample_size]
        best: str | None = None
        for f in candidates:
            d = _extract_last_date(f)
            if d and (best is None or d > best):
                best = d
        return best
    except Exception:
        logger.debug("Failed to extract date from CSV files")

    return None


def _scan_data_status(data_root: Path) -> dict[str, DataTypeStatus]:
    """实时扫描 data/ 目录生成数据状态（Feature #16 回退路径）。"""
    result: dict[str, DataTypeStatus] = {}

    scan_config = {
        "kline": "kline/cn-equity/day/qfq",
        "weekly": "kline/cn-equity/week/qfq",
        "index": "index",
        "financial": "financial",
        "sector": "sector",
        "mktcap": "snapshots/cn-equity/mktcap",
    }

    for data_type, subdir in scan_config.items():
        dir_path = data_root / subdir
        if not dir_path.exists():
            result[data_type] = DataTypeStatus()
            continue

        csv_files = list(dir_path.glob("*.csv"))
        count = len(csv_files)
        latest_date = _get_latest_date_from_csvs(csv_files)

        result[data_type] = DataTypeStatus(
            synced=count > 0,
            count=count,
            latest_date=latest_date,
        )

    return result


def _write_data_status_cache(
    data_root: Path, status: dict[str, DataTypeStatus],
) -> None:
    """将扫描结果写入 data/meta/data_status.json 缓存。"""
    meta_dir = data_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)

    cache_data = {
        key: {"synced": s.synced, "count": s.count, "latest_date": s.latest_date}
        for key, s in status.items()
    }

    cache_path = meta_dir / "data_status.json"
    cache_path.write_text(
        json.dumps(cache_data, ensure_ascii=False, indent=2), encoding="utf-8",
    )


def _check_data_outdated(latest_trading_date: str | None) -> tuple[bool, int]:
    """检查数据是否过期（超过 2 个交易日未更新）。

    简化实现：使用自然日差 > 3 天判断（考虑周末），
    因为 2 个交易日在包含周末时 = 最多 4 个自然日。

    Returns:
        (is_outdated, days_since_update)
    """
    if not latest_trading_date:
        return False, 0

    try:
        latest = datetime.strptime(latest_trading_date, "%Y-%m-%d").date()
        today = date.today()
        delta_days = (today - latest).days
        # 超过 3 个自然日视为数据过期（约等于 2 个交易日）
        return delta_days > 3, delta_days
    except (ValueError, TypeError):
        return False, 0


def read_data_status_cache(data_root: Path) -> dict[str, DataTypeStatus]:
    """读取 data/meta/data_status.json 缓存。

    如果缓存不存在，返回空状态（后续由 Feature #16 实现实时扫描回退）。
    """
    cache_path = data_root / "meta" / "data_status.json"
    result: dict[str, DataTypeStatus] = {}

    data_types = ["kline", "weekly", "index", "financial", "sector", "mktcap"]

    if cache_path.exists():
        try:
            raw = json.loads(cache_path.read_text(encoding="utf-8"))
            for dt in data_types:
                if dt in raw:
                    item = raw[dt]
                    result[dt] = DataTypeStatus(
                        synced=item.get("synced", False),
                        count=item.get("count", 0),
                        latest_date=item.get("latest_date"),
                    )
                else:
                    result[dt] = DataTypeStatus()
        except Exception:
            logger.warning("Failed to read data_status.json, using defaults")
            for dt in data_types:
                result[dt] = DataTypeStatus()
    else:
        # Feature #16: 缓存不存在时回退到实时扫描
        if data_root.exists():
            result = _scan_data_status(data_root)
            _write_data_status_cache(data_root, result)
            return result
        else:
            for dt in data_types:
                result[dt] = DataTypeStatus()

    return result


def get_latest_trading_date(data_status: dict[str, DataTypeStatus]) -> str | None:
    """从数据状态中提取最近交易日。

    优先使用 kline 的 latest_date，其次 index。
    """
    for key in ("kline", "index"):
        status = data_status.get(key)
        if status and status.latest_date:
            return status.latest_date
    return None


def _load_strategies_info(project_root: Path) -> list[StrategyInfo]:
    """加载策略配置信息。"""
    config_path = project_root / "configs" / "strategies.json"
    if not config_path.exists():
        return []

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
        return [
            StrategyInfo(
                name=name,
                description=cfg.get("description", ""),
                enabled=cfg.get("enabled", True),
            )
            for name, cfg in config.items()
        ]
    except Exception:
        logger.warning("Failed to load strategies.json")
        return []


def _get_latest_selection(project_root: Path) -> LatestSelectionSummary | None:
    """获取最近一次选股结果摘要。

    扫描 output/selection/ 目录，找到最新的选股结果文件。
    """
    selection_dir = project_root / "output" / "selection"
    if not selection_dir.exists():
        return None

    # 查找所有日期子目录或直接的 JSON 文件
    latest_file: Path | None = None
    latest_mtime: float = 0

    for json_file in selection_dir.rglob("*.json"):
        if json_file.name == "summary.json":
            continue
        mtime = json_file.stat().st_mtime
        if mtime > latest_mtime:
            latest_mtime = mtime
            latest_file = json_file

    if latest_file is None:
        return None

    try:
        data = json.loads(latest_file.read_text(encoding="utf-8"))
        picks = data.get("picks", [])
        return LatestSelectionSummary(
            date=data.get("date", ""),
            strategy=data.get("strategy", ""),
            stock_count=len(picks),
        )
    except Exception:
        logger.warning(f"Failed to parse selection result: {latest_file}")
        return None


def _get_latest_backtest(project_root: Path) -> LatestBacktestSummary | None:
    """获取最近一次回测结果摘要。

    扫描 output/backtest/ 目录，找到最新的回测结果 JSON 文件。
    """
    backtest_dir = project_root / "output" / "backtest"
    if not backtest_dir.exists():
        return None

    latest_file: Path | None = None
    latest_mtime: float = 0

    for json_file in backtest_dir.glob("*.json"):
        mtime = json_file.stat().st_mtime
        if mtime > latest_mtime:
            latest_mtime = mtime
            latest_file = json_file

    if latest_file is None:
        return None

    try:
        data = json.loads(latest_file.read_text(encoding="utf-8"))
        metrics = data.get("metrics", {})
        period = data.get("period", {})
        strategy = data.get("strategy", data.get("strategy_name", ""))

        date_range = ""
        if period:
            start = period.get("start", "")
            end = period.get("end", "")
            if start and end:
                date_range = f"{start} ~ {end}"

        return LatestBacktestSummary(
            strategy_name=strategy,
            total_return=metrics.get("total_return", 0.0),
            date_range=date_range,
        )
    except Exception:
        logger.warning(f"Failed to parse backtest result: {latest_file}")
        return None


def get_dashboard_overview() -> DashboardOverviewResponse:
    """聚合所有仪表板数据并返回响应。

    从多个数据源汇总信息，构建完整的仪表板概览：
    1. 数据同步状态（6 种数据类型）
    2. 最近交易日期
    3. 策略列表（启用/总数）
    4. 最近选股结果摘要
    5. 最近回测结果摘要
    6. 数据过期提醒（Feature #14）

    Returns:
        DashboardOverviewResponse: 包含上述所有字段的响应对象。
    """
    project_root = _get_project_root()
    data_root = project_root / "data"

    # 1. 数据状态
    data_status = read_data_status_cache(data_root)

    # 2. 最近交易日
    latest_trading_date = get_latest_trading_date(data_status)

    # 3. 策略信息
    strategies = _load_strategies_info(project_root)
    enabled_count = sum(1 for s in strategies if s.enabled)

    # 4. 最近选股结果
    latest_selection = _get_latest_selection(project_root)

    # 5. 最近回测结果
    latest_backtest = _get_latest_backtest(project_root)

    # 6. 数据过期检查 (Feature #14)
    data_outdated, data_outdated_days = _check_data_outdated(latest_trading_date)

    return DashboardOverviewResponse(
        data_status=data_status,
        latest_trading_date=latest_trading_date,
        strategies=strategies,
        enabled_count=enabled_count,
        total_count=len(strategies),
        latest_selection=latest_selection,
        latest_backtest=latest_backtest,
        data_outdated=data_outdated,
        data_outdated_days=data_outdated_days,
    )
