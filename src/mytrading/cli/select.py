"""选股 CLI 模块 — 数据类型、辅助函数和结果合并。"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import StrategyBase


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
    stop_prices: dict[str, float | None] = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)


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


def _run_strategy(
    strategy: StrategyBase,
    select_date: pd.Timestamp,
    data: dict[str, pd.DataFrame],
) -> SelectionResult:
    """运行单个策略并返回选股结果。"""
    import time
    start = time.time()
    picks = strategy.select(select_date, data)
    stop_prices = _stop_prices_for_picks(strategy, select_date, data, picks)
    elapsed = time.time() - start

    return SelectionResult(
        strategy=strategy.name,
        strategy_alias=_get_strategy_alias(strategy),
        date=str(select_date.date()),
        picks=picks,
        total_stocks=len(data),
        elapsed_seconds=round(elapsed, 2),
        stop_prices=stop_prices,
        metadata=strategy.get_strategy_metadata(),
    )


def _stop_prices_for_picks(
    strategy: StrategyBase,
    select_date: pd.Timestamp,
    data: dict[str, pd.DataFrame],
    picks: list[str],
) -> dict[str, float | None]:
    stops: dict[str, float | None] = {}
    target = pd.Timestamp(select_date)
    for code in picks:
        try:
            hist = data[code][pd.to_datetime(data[code]["date"]) <= target]
            stop = strategy.get_initial_stop_price(hist)
            stops[code] = None if stop is None else round(float(stop), 4)
        except Exception:
            stops[code] = None
    return stops


def _consolidate_picks(
    results: list[SelectionResult],
    data: dict[str, pd.DataFrame],
    select_date: pd.Timestamp,
    paths: MarketDataPaths,
) -> list[dict]:
    """Merge picks across strategies; attach name, 盈亏比, market cap; sort descending."""
    stock_strategies: dict[str, list[str]] = {}
    stock_stops: dict[str, list[float]] = {}
    for r in results:
        for code in r.picks:
            stock_strategies.setdefault(code, []).append(r.strategy_alias)
            stop = r.stop_prices.get(code)
            if stop is not None:
                stock_stops.setdefault(code, []).append(float(stop))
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
                "计划止损价": _min_stop(stock_stops.get(code, [])),
                "盈亏比": round(plr, 4),
                "市值(亿元)": round(caps.get(code, 0.0), 2),
            }
        )
    rows.sort(key=lambda x: x["盈亏比"], reverse=True)
    return rows


def _min_stop(stops: list[float]) -> float | None:
    return round(min(stops), 4) if stops else None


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


from mytrading.cli.select_runner import run_selection  # noqa: F401 — re-export
