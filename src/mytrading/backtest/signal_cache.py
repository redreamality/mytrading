# ABOUTME: 信号预计算与日期过滤工具。提供信号表转 date->codes 索引、DataFrame 日期过滤、
# 输入数据日期标准化等纯函数，供回测引擎快速路径使用。
"""
回测引擎 — 信号预计算 / 日期工具 / 候选排序

提供信号表索引构建、DataFrame 日期过滤、候选按 signal_score 排序。
"""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from mytrading.strategies import StrategyBase


def rank_picks_by_score(
    picks: list[str], data: dict[str, pd.DataFrame],
    current_date: date, strategy: "StrategyBase",
) -> list[str]:
    """按 strategy.get_signal_score 降序排序候选；max_positions 限制下选 top-N。"""
    if not picks or len(picks) <= 1:
        return list(picks)
    scored: list[tuple[float, str]] = []
    for code in picks:
        if code not in data:
            continue
        hist = filter_by_date(data[code], current_date, "le")
        if hist.empty:
            continue
        try:
            score = float(strategy.get_signal_score(hist))
        except Exception:
            score = 0.0
        scored.append((score, code))
    scored.sort(key=lambda t: t[0], reverse=True)
    return [c for _, c in scored]


def build_signal_index(
    strategy: StrategyBase,
    data: dict[str, pd.DataFrame],
    trading_days: list[date],
) -> dict[date, list[str]] | None:
    """
    尝试从策略预计算信号表，返回 date -> [code, ...] 索引。

    如果策略未实现 ``precompute_signals`` 或返回 None，则返回 None（
    调用方应退回到逐日 select）。
    """
    signal_table = strategy.precompute_signals(data, trading_days)
    if signal_table is None:
        return None

    date_to_codes: dict[date, list[str]] = {}
    for code, dates in signal_table.items():
        for d in dates:
            date_to_codes.setdefault(d, []).append(code)
    return date_to_codes


# -- date utilities ---------------------------------------------------------

def filter_by_date(
    df: pd.DataFrame, target_date: date, op: str = "le",
) -> pd.DataFrame:
    """
    按日期过滤 DataFrame，兼容 datetime.date 和 datetime64 两种格式。

    Parameters
    ----------
    op : str
        "le" (<=) 或 "eq" (==)
    """
    if df.empty:
        return df

    date_col = df["date"]
    ts = pd.Timestamp(target_date)

    if pd.api.types.is_datetime64_any_dtype(date_col):
        if date_col.is_monotonic_increasing:
            if op == "le":
                end = date_col.searchsorted(ts, side="right")
                return df.iloc[:end]
            left = date_col.searchsorted(ts, side="left")
            right = date_col.searchsorted(ts, side="right")
            return df.iloc[left:right]
        if op == "le":
            return df[date_col <= ts]
        return df[date_col == ts]

    sample = date_col.dropna().iloc[0] if date_col.notna().any() else None
    if isinstance(sample, str):
        converted = pd.to_datetime(date_col, errors="coerce").dt.normalize()
        if op == "le":
            return df[converted <= ts]
        return df[converted == ts]

    if op == "le":
        return df[date_col <= target_date]
    return df[date_col == target_date]


def normalize_input_dates(
    data: dict[str, pd.DataFrame],
) -> dict[str, pd.DataFrame]:
    """将 date 列统一为 datetime64[ns]（午夜），提升比较稳定性。"""
    normalized: dict[str, pd.DataFrame] = {}
    for code, df in data.items():
        if "date" not in df.columns:
            normalized[code] = df
            continue
        if _already_normalized_dates(df["date"]):
            normalized[code] = df
            continue
        out = df.copy()
        out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.normalize()
        out = out.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
        normalized[code] = out
    return normalized


def _already_normalized_dates(date_col: pd.Series) -> bool:
    if not pd.api.types.is_datetime64_any_dtype(date_col):
        return False
    if date_col.isna().any() or not date_col.is_monotonic_increasing:
        return False
    return bool(date_col.dt.normalize().equals(date_col))
