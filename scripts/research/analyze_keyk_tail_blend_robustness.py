from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE = "reclaim2_big_tail0"
FOCUS = ("reclaim2_big_tail5", "reclaim2_big_tail10", "reclaim2_big_tail20")


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = _read_rows(Path(args.summary))
    scoped = _scoped_aggregates(rows)
    yearly = _yearly_aggregates(rows)
    deltas = _delta_rows(scoped)
    concentration = _concentration_rows(rows)
    worst = _worst_rows(rows, args.worst_count)
    _write_csv(out_dir / "scope_summary.csv", scoped)
    _write_csv(out_dir / "year_summary.csv", yearly)
    _write_csv(out_dir / "delta_vs_tail0.csv", deltas)
    _write_csv(out_dir / "return_concentration.csv", concentration)
    _write_csv(out_dir / "worst_windows.csv", worst)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "scope_summary": scoped}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_recommendation(out_dir / "recommendation.md", scoped, deltas, concentration)
    print(json.dumps({"out_dir": str(out_dir), "scopes": len(scoped), "years": len(yearly)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Audit robustness of reclaim2 + filtered tail blends.")
    p.add_argument("--summary", default="artifacts/backtest/keyk_reclaim2_filtered_tail_blend/summary.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_reclaim2_filtered_tail_robustness")
    p.add_argument("--worst-count", type=int, default=8)
    return p.parse_args()


def _read_rows(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(_typed(row))
    return rows


def _typed(row: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = dict(row)
    for key in ("tail_weight", "total_return", "max_drawdown", "sharpe_ratio"):
        out[key] = float(row[key])
    for key in ("base_trades", "tail_trades", "total_trades"):
        out[key] = int(row[key])
    out["start_year"] = int(str(row["start"])[:4])
    out["end_year"] = int(str(row["end"])[:4])
    return out


def _scoped_aggregates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for scope, items in _scope_map(rows).items():
        out.extend({"scope": scope, **row} for row in feature_matrix._aggregate(items))
    return out


def _scope_map(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    return {
        "all": rows,
        "clean_pre_2025": [r for r in rows if r["end"] < "2025-01-01"],
        "touch_2025": [r for r in rows if r["start"] <= "2025-12-31" and r["end"] >= "2025-01-01"],
        "post_2024": [r for r in rows if r["start"] >= "2025-01-01"],
        "stress_2022_2023": [r for r in rows if "2022-01-01" <= r["start"] <= "2023-12-31"],
    }


def _yearly_aggregates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({r["start_year"] for r in rows}):
        items = [r for r in rows if r["start_year"] == year]
        out.extend({"start_year": year, **row} for row in feature_matrix._aggregate(items))
    return out


def _delta_rows(scoped: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    by_key = {(r["scope"], r["variant"]): r for r in scoped}
    for scope in sorted({r["scope"] for r in scoped}):
        base = by_key[(scope, BASE)]
        for variant in sorted(v for s, v in by_key if s == scope and v != BASE):
            row = by_key[(scope, variant)]
            out.append({
                "scope": scope, "variant": variant,
                "pf_delta": row["window_profit_factor"] - base["window_profit_factor"],
                "payoff_delta": row["payoff_ratio"] - base["payoff_ratio"],
                "avg_return_delta": row["avg_return"] - base["avg_return"],
                "worst_return_delta": row["worst_return"] - base["worst_return"],
                "worst_drawdown_delta": row["worst_drawdown"] - base["worst_drawdown"],
                "positive_windows_delta": row["positive_windows"] - base["positive_windows"],
            })
    return out


def _concentration_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for scope, items in _scope_map(rows).items():
        for variant in sorted({r["variant"] for r in items}):
            returns = sorted([r["total_return"] for r in items if r["variant"] == variant and r["total_return"] > 0], reverse=True)
            positive_sum = sum(returns)
            out.append({
                "scope": scope, "variant": variant, "positive_sum": positive_sum,
                "top3_positive_share": sum(returns[:3]) / positive_sum if positive_sum else 0.0,
                "top5_positive_share": sum(returns[:5]) / positive_sum if positive_sum else 0.0,
                "top_positive_return": returns[0] if returns else 0.0,
            })
    return out


def _worst_rows(rows: list[dict[str, Any]], count: int) -> list[dict[str, Any]]:
    out = []
    for variant in sorted({r["variant"] for r in rows}):
        worst = sorted([r for r in rows if r["variant"] == variant], key=lambda r: r["total_return"])[:count]
        out.extend({
            "variant": variant, "window": r["window"], "start": r["start"], "end": r["end"],
            "total_return": r["total_return"], "max_drawdown": r["max_drawdown"],
        } for r in worst)
    return out


def _write_recommendation(path: Path, scoped, deltas, concentration) -> None:
    clean = {r["variant"]: r for r in scoped if r["scope"] == "clean_pre_2025"}
    all_scope = {r["variant"]: r for r in scoped if r["scope"] == "all"}
    conc = {(r["scope"], r["variant"]): r for r in concentration}
    tail10_delta = next(r for r in deltas if r["scope"] == "clean_pre_2025" and r["variant"] == "reclaim2_big_tail10")
    lines = [
        "# KeyK Tail Blend Robustness",
        "",
        "## Decision",
        "",
        "- `tail10` 是当前更均衡的候选：clean pre-2025 仍提升 PF，且回撤扩张有限。",
        "- `tail20` 全样本 PF 最高，但 clean pre-2025 的最差窗口和回撤扩张更大。",
        "- `tail5` 最保守，适合先做小权重实盘观察或下一轮生产化提案的默认下限。",
        "",
        "## Evidence",
        "",
        _line("all tail10", all_scope["reclaim2_big_tail10"], conc[("all", "reclaim2_big_tail10")]),
        _line("clean pre-2025 tail10", clean["reclaim2_big_tail10"], conc[("clean_pre_2025", "reclaim2_big_tail10")]),
        _line("clean pre-2025 tail20", clean["reclaim2_big_tail20"], conc[("clean_pre_2025", "reclaim2_big_tail20")]),
        f"- clean pre-2025 tail10 vs tail0: PF +{tail10_delta['pf_delta']:.2f}, "
        f"avg return +{tail10_delta['avg_return_delta']:.2%}, worst {tail10_delta['worst_return_delta']:.2%}, "
        f"max DD {tail10_delta['worst_drawdown_delta']:.2%}.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _line(label: str, row: dict[str, Any], conc: dict[str, Any]) -> str:
    return (
        f"- {label}: PF {row['window_profit_factor']:.2f}, payoff {row['payoff_ratio']:.2f}, "
        f"avg {row['avg_return']:.2%}, worst {row['worst_return']:.2%}, "
        f"DD {row['worst_drawdown']:.2%}, top3 share {conc['top3_positive_share']:.1%}."
    )


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    raise SystemExit(main())
