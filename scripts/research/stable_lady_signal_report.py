from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median

try:
    from stable_lady_stop_variants import VARIANTS, VARIANT_DESCRIPTIONS
except ModuleNotFoundError:
    from scripts.research.stable_lady_stop_variants import VARIANTS, VARIANT_DESCRIPTIONS


def summarize(cases: list[dict], coverage: list[dict]) -> dict[str, list[dict]]:
    by_window, by_variant = [], []
    coverage_map = {row["window"]: row for row in coverage}
    for key in sorted({(r["window"], r["variant"]) for r in cases}):
        rows = [r for r in cases if (r["window"], r["variant"]) == key]
        by_window.append(_summary_row(rows, coverage_map[key[0]], {"window": key[0], "variant": key[1]}))
    for variant in VARIANTS:
        rows = [r for r in cases if r["variant"] == variant]
        by_variant.append(_summary_row(rows, {}, {"variant": variant}))
    return {"window": by_window, "variant": by_variant}


def write_outputs(out_dir: Path, cases: list[dict], trades: list[dict], coverage: list[dict]) -> dict:
    summaries = summarize(cases, coverage)
    _write_csv(out_dir / "all_signal_cases.csv", cases)
    _write_csv(out_dir / "all_signal_trades.csv", trades)
    _write_csv(out_dir / "window_summary.csv", summaries["window"])
    _write_csv(out_dir / "variant_summary.csv", summaries["variant"])
    _write_csv(out_dir / "exit_reason_counts.csv", _reason_counts(cases))
    _write_json(out_dir / "summary.json", summaries, coverage)
    _write_report(out_dir / "README.md", summaries, coverage)
    return summaries


def _summary_row(rows: list[dict], coverage: dict, base: dict) -> dict:
    returns = [float(r["weighted_return"]) for r in rows]
    gains = sum(r for r in returns if r > 0)
    losses = -sum(r for r in returns if r < 0)
    base.update({
        "signals": coverage.get("signals", len(rows)),
        "cases": len(rows),
        "mean_return": sum(returns) / len(returns) if returns else 0.0,
        "median_return": median(returns) if returns else 0.0,
        "win_rate": sum(r > 0 for r in returns) / len(returns) if returns else 0.0,
        "profit_factor": gains / losses if losses else 0.0,
        "worst_return": min(returns) if returns else 0.0,
        "avg_holding_days": sum(r["holding_days"] for r in rows) / len(rows) if rows else 0.0,
        "data_end_liquidations": sum(r["reason_key"] == "data_end_liquidation" for r in rows),
    })
    return base


def _reason_counts(cases: list[dict]) -> list[dict]:
    counter = Counter((r["window"], r["variant"], r["reason_key"]) for r in cases)
    return [{"window": w, "variant": v, "reason_key": k, "count": n} for (w, v, k), n in counter.items()]


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, summaries: dict, coverage: list[dict]) -> None:
    path.write_text(json.dumps({"coverage": coverage, **summaries}, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_report(path: Path, summaries: dict, coverage: list[dict]) -> None:
    lines = [
        "# 稳定版少妇战法止损信号级验证",
        "",
        "组合回测会受资金和持仓上限影响，本报告按信号逐笔独立验证。",
        "执行口径：T 日出现信号，T+1 开盘买入；买入当日不判断卖出；之后按日终信号决策，次日开盘卖出。",
        "",
    ]
    lines += ["## 止损变体", "", "| 变体 | 含义 |", "| --- | --- |"]
    lines += [f"| `{name}` | {VARIANT_DESCRIPTIONS.get(name, '')} |" for name in VARIANTS]
    lines += [""]
    lines += ["## 覆盖率", "", "| 区间 | 信号 | 可执行 | 无次日K线 |", "| --- | ---: | ---: | ---: |"]
    lines += [f"| {r['window']} | {r['signals']} | {r['executable_signals']} | {r['skipped_no_next_bar']} |" for r in coverage]
    lines += ["", "## 全区间汇总", "", "| 变体 | 案例 | 均值 | 中位数 | 胜率 | 盈亏比 | 最差 | 平均持仓 |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in summaries["variant"]:
        lines.append(_variant_line(row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _variant_line(row: dict) -> str:
    return (
        f"| `{row['variant']}` | {row['cases']} | {row['mean_return']:.2%} | "
        f"{row['median_return']:.2%} | {row['win_rate']:.2%} | "
        f"{row['profit_factor']:.2f} | {row['worst_return']:.2%} | "
        f"{row['avg_holding_days']:.2f} |"
    )
