"""P4 S1 研究结果汇总。"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

VARIANTS = ("fixed10", "s1_full", "s1_half_s2")


def summarize(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    usable = trades[trades.status == "filled"]
    rows = []
    for (year, variant), group in trades.groupby(["year", "variant"]):
        values = usable[(usable.year == year) & (usable.variant == variant)].net_return.dropna()
        rows.append({"year": year, "variant": variant, "events": len(group),
                     "filled": len(values), "fill_rate": len(values) / len(group),
                     "mean": values.mean(), "median": values.median(),
                     "win_rate": (values > 0).mean(), "q05": values.quantile(.05),
                     "q10": values.quantile(.10), "s1_rate": group.s1_seen.mean(),
                     "blocked_mean": group.blocked.mean()})
    for variant, group in trades.groupby("variant"):
        values = usable[usable.variant == variant].net_return.dropna()
        rows.append({"year": "all", "variant": variant, "events": len(group),
                     "filled": len(values), "fill_rate": len(values) / len(group),
                     "mean": values.mean(), "median": values.median(),
                     "win_rate": (values > 0).mean(), "q05": values.quantile(.05),
                     "q10": values.quantile(.10), "s1_rate": group.s1_seen.mean(),
                     "blocked_mean": group.blocked.mean()})
    return pd.DataFrame(rows)


def compare_variants(trades: pd.DataFrame) -> pd.DataFrame:
    wide = trades.pivot_table(index=["code", "signal_date"], columns="variant", values="net_return")
    rows = []
    for variant in VARIANTS[1:]:
        delta = wide[variant] - wide["fixed10"]
        rows.append({"variant": variant, "pairs": int(delta.notna().sum()),
                     "mean_delta": delta.mean(), "median_delta": delta.median(),
                     "q05_delta": delta.quantile(.05),
                     "positive_delta_rate": (delta > 0).mean()})
    return pd.DataFrame(rows)


def write_readme(out: Path, events: int, trades: pd.DataFrame) -> None:
    effective = int(trades[["code", "signal_date"]].drop_duplicates().shape[0]) if not trades.empty else 0
    text = ("# P4 S1 exit study\n\n"
            f"读取 {events} 个 P2 signal 入场事件，实际完成 20 日路径 {effective} 个；"
            "T 日收盘识别、T+1 开盘成交；"
            "S1 基线包含 20 日加速、60 日高位、20 日中位量比 2、3% 长阴和收盘位置。\n\n"
            "日线数据不能验证盘中成交；blocked 表示跌停/数据约束下未成交。"
            "收益含项目默认交易成本和 0.1% 买卖滑点。\n\n")
    (out / "README.md").write_text(text, encoding="utf-8")
