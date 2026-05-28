from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd


CANDIDATE_COLUMNS = (
    "stock_code",
    "stock_name",
    "industry",
    "industry_confirmed",
    "latest_announcement_date",
    "latest_announcement_title",
    "confirmation_score",
    "gross_margin_rising",
    "revenue_growing",
    "dnrnp_growing",
    "ocf_healthy",
    "last_close",
    "pe_ttm",
    "pe_3y_percentile",
    "notes",
)


def write_outputs(
    candidates: pd.DataFrame,
    funnel_stats: dict,
    output_dir: Path,
    run_date: date,
) -> dict[str, Path]:
    run_dir = Path(output_dir) / run_date.strftime("%Y-%m-%d")
    run_dir.mkdir(parents=True, exist_ok=True)

    csv_path = run_dir / "candidates.csv"
    ordered = _order_columns(candidates)
    ordered.to_csv(csv_path, index=False, encoding="utf-8-sig")

    stats_path = run_dir / "funnel_stats.json"
    stats_path.write_text(
        json.dumps(funnel_stats, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    md_path = run_dir / "report.md"
    md_path.write_text(_render_markdown(ordered, funnel_stats, run_date), encoding="utf-8")

    return {"candidates": csv_path, "funnel_stats": stats_path, "report": md_path}


def _order_columns(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=list(CANDIDATE_COLUMNS))
    extras = [c for c in df.columns if c not in CANDIDATE_COLUMNS]
    keep = [c for c in CANDIDATE_COLUMNS if c in df.columns] + extras
    return df[keep].copy()


def _render_markdown(candidates: pd.DataFrame, funnel_stats: dict, run_date: date) -> str:
    lines = [
        f"# RQ2 候选池报告 ({run_date.isoformat()})",
        "",
        "## 漏斗各步命中数",
        "",
        "| 步骤 | 输入 | 输出 | 耗时(s) |",
        "|---|---|---|---|",
    ]
    for step in funnel_stats.get("steps", []):
        lines.append(
            f"| {step['name']} | {step.get('input', '-')} | {step['output']} | {step.get('elapsed_s', '-')} |"
        )

    lines += ["", "## 运行元信息", ""]
    for k, v in funnel_stats.get("metadata", {}).items():
        lines.append(f"- **{k}**: {v}")

    lines += ["", "## 候选股清单", ""]
    if candidates.empty:
        lines.append("_本轮无候选股通过漏斗。_")
    else:
        cols_to_show = [
            c
            for c in (
                "stock_code",
                "stock_name",
                "industry",
                "industry_confirmed",
                "latest_announcement_date",
                "confirmation_score",
                "pe_ttm",
            )
            if c in candidates.columns
        ]
        lines.append(candidates[cols_to_show].to_markdown(index=False))

    lines.append("")
    return "\n".join(lines)
