from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from statistics import median


def write_research_outputs(
    out_dir: Path,
    rows: list[dict],
    *,
    run_metadata: dict,
) -> None:
    aggregates = _aggregate(rows)
    _write_csv(out_dir / "window_summary.csv", rows)
    _write_csv(out_dir / "profile_summary.csv", aggregates)
    _write_csv(out_dir / "exit_reason_counts.csv", _reason_rows(rows))
    payload = {
        "generated_at": datetime.now().isoformat(),
        "run": run_metadata,
        "profiles": aggregates,
        "windows": rows,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default),
        encoding="utf-8",
    )
    _write_readme(out_dir / "README.md", aggregates, rows, run_metadata)


def _aggregate(rows: list[dict]) -> list[dict]:
    result = []
    for profile in sorted({row["profile"] for row in rows}):
        selected = [row for row in rows if row["profile"] == profile]
        sharpes = [float(row["sharpe_ratio"]) for row in selected]
        returns = [float(row["total_return"]) for row in selected]
        drawdowns = [float(row["max_drawdown"]) for row in selected]
        profit_factors = [float(row["profit_factor"]) for row in selected]
        result.append(
            {
                "profile": profile,
                "windows_completed": len(selected),
                "sharpe_median": median(sharpes),
                "sharpe_min": min(sharpes),
                "return_median": median(returns),
                "return_min": min(returns),
                "dd_max": max(drawdowns),
                "profit_factor_median": median(profit_factors),
                "trades_total": sum(int(row["total_trades"]) for row in selected),
                "positive_sharpe_windows": sum(value > 0 for value in sharpes),
                "params_json": selected[0]["params_json"],
            }
        )
    return sorted(
        result,
        key=lambda row: (
            -row["sharpe_median"],
            -row["sharpe_min"],
            row["dd_max"],
        ),
    )


def _reason_rows(rows: list[dict]) -> list[dict]:
    result = []
    for row in rows:
        counts = json.loads(row["exit_reasons_json"])
        result.extend(
            {
                "profile": row["profile"],
                "window": row["window"],
                "reason_key": reason,
                "count": count,
            }
            for reason, count in sorted(counts.items())
        )
    return result


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _json_default(value):
    if isinstance(value, complex):
        return None
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _write_readme(path: Path, aggregates: list[dict], rows: list[dict], metadata: dict) -> None:
    lines = [
        "# 黄线首回踩退出自动研究",
        "",
        "执行口径：信号日收盘确认，下一交易日开盘买入；卖出也在决策后下一交易日开盘执行。",
        f"模式：`{metadata['mode']}`；阶段：`{metadata['stage']}`；初始资金：{metadata['initial_capital']:.0f}。",
        f"Sharpe 口径：`{metadata['sharpe_basis']}`；窗口表同时保留引擎原始 Sharpe 字段。",
        "每完成一个窗口都会重写本目录汇总，因此中断后仍可核对已完成结果。",
        "",
        "## 跨窗口排名",
        "",
        "| profile | 窗口 | Sharpe中位 | Sharpe最差 | 收益中位 | 最差收益 | 最大回撤 | PF中位 | 交易数 | 正Sharpe窗口 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in aggregates:
        lines.append(
            f"| `{row['profile']}` | {row['windows_completed']} | {row['sharpe_median']:.2f} | "
            f"{row['sharpe_min']:.2f} | {row['return_median']:.2%} | {row['return_min']:.2%} | "
            f"{row['dd_max']:.2%} | {row['profit_factor_median']:.2f} | {row['trades_total']} | "
            f"{row['positive_sharpe_windows']} |"
        )
    lines += [
        "",
        "## 窗口明细",
        "",
        "| profile | window | 市场 | 信号 | 收益 | 回撤 | Sharpe | 胜率 | PF | 交易数 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            f"| `{row['profile']}` | {row['window']} | {row['regime']} | {row['signal_count']} | "
            f"{row['total_return']:.2%} | {row['max_drawdown']:.2%} | {row['sharpe_ratio']:.2f} | "
            f"{row['win_rate']:.2%} | {row['profit_factor']:.2f} | {row['total_trades']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
