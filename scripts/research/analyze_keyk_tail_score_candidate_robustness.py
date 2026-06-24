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


BASE = "scoreexit_base_w0"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = [r for r in _read_rows(Path(args.summary)) if r["variant"] in _items(args.variants)]
    yearly = _yearly_summary(rows)
    leave_one = _leave_one_year_out(rows)
    deltas = _delta_vs_base(yearly + leave_one, args.base_variant)
    downside = _downside_concentration(rows)
    _write_csv(out_dir / "year_summary.csv", yearly)
    _write_csv(out_dir / "leave_one_year_out.csv", leave_one)
    _write_csv(out_dir / "delta_vs_base.csv", deltas)
    _write_csv(out_dir / "downside_concentration.csv", downside)
    _write_recommendation(out_dir / "recommendation.md", yearly, leave_one, downside, args.default_variant)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args)}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Robustness audit for key_k tail score candidate.")
    p.add_argument("--summary", default="artifacts/backtest/keyk_tail_score_exit_matrix/summary.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_score_candidate_robustness")
    p.add_argument("--variants", default="scoreexit_base_w0,score_lte32_time120_w10,score_lte32_time60_w10,score_lte32_time120_w15")
    p.add_argument("--default-variant", default="score_lte32_time120_w10")
    p.add_argument("--base-variant", default=BASE)
    return p.parse_args()


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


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
        out[key] = int(float(row[key]))
    out["start_year"] = int(str(row["start"])[:4])
    return out


def _yearly_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({r["start_year"] for r in rows}):
        subset = [r for r in rows if r["start_year"] == year]
        out.extend({"scope": f"start_year_{year}", "excluded_year": "", **r} for r in feature_matrix._aggregate(subset))
    return out


def _leave_one_year_out(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({r["start_year"] for r in rows}):
        subset = [r for r in rows if r["start_year"] != year]
        out.extend({"scope": f"exclude_{year}", "excluded_year": year, **r} for r in feature_matrix._aggregate(subset))
    return out


def _delta_vs_base(rows: list[dict[str, Any]], base_variant: str = BASE) -> list[dict[str, Any]]:
    by_key = {(r["scope"], r["variant"]): r for r in rows}
    out = []
    for scope in sorted({r["scope"] for r in rows}):
        base = by_key.get((scope, base_variant))
        if base is None:
            continue
        for variant in sorted(v for s, v in by_key if s == scope and v != base_variant):
            row = by_key[(scope, variant)]
            out.append({
                "scope": scope, "variant": variant,
                "pf_delta": row["window_profit_factor"] - base["window_profit_factor"],
                "payoff_delta": row["payoff_ratio"] - base["payoff_ratio"],
                "avg_return_delta": row["avg_return"] - base["avg_return"],
                "worst_return_delta": row["worst_return"] - base["worst_return"],
                "worst_drawdown_delta": row["worst_drawdown"] - base["worst_drawdown"],
            })
    return out


def _downside_concentration(rows: list[dict[str, Any]], worst_n: int = 5) -> list[dict[str, Any]]:
    out = []
    for variant in sorted({r["variant"] for r in rows}):
        losses = sorted([r["total_return"] for r in rows if r["variant"] == variant and r["total_return"] < 0])
        total_loss = abs(sum(losses))
        out.append({
            "variant": variant, "loss_windows": len(losses), "total_loss": total_loss,
            "worst_n_loss_share": abs(sum(losses[:worst_n])) / total_loss if total_loss else 0.0,
            "worst_return": losses[0] if losses else 0.0,
        })
    return out


def _write_recommendation(path: Path, yearly, leave_one, downside, default_variant: str) -> None:
    y = [r for r in yearly if r["variant"] == default_variant]
    loo = [r for r in leave_one if r["variant"] == default_variant]
    down = next(r for r in downside if r["variant"] == default_variant)
    min_year = min(y, key=lambda r: r["window_profit_factor"])
    min_leave = min(loo, key=lambda r: r["window_profit_factor"])
    weak_rows = pd.DataFrame([r for r in yearly if r["scope"] == min_year["scope"]])
    weak_rows = weak_rows.sort_values("window_profit_factor", ascending=False)
    best_weak = weak_rows.iloc[0]
    lines = [
        "# KeyK Tail Score Candidate Robustness", "",
        "## Decision", "",
        f"- `{default_variant}` does not rely on one excluded start year: worst leave-one-year-out PF "
        f"{min_leave['window_profit_factor']:.2f} in `{min_leave['scope']}`.",
        f"- Weakest start-year bucket is `{min_year['scope']}` with PF {min_year['window_profit_factor']:.2f}, "
        f"avg {min_year['avg_return']:.2%}, worst {min_year['worst_return']:.2%}.",
        f"- Best variant inside `{min_year['scope']}` is `{best_weak['variant']}` with PF "
        f"{best_weak['window_profit_factor']:.2f}; this bucket remains the main regime risk.",
        f"- Downside concentration: worst 5 loss windows explain {down['worst_n_loss_share']:.1%} of total negative windows.",
        "", "## Year Summary", "",
    ]
    lines.extend(pd.DataFrame(y).to_markdown(index=False).splitlines())
    lines.extend(["", f"## Weak Bucket Comparison: {min_year['scope']}", ""])
    lines.extend(weak_rows.to_markdown(index=False).splitlines())
    lines.extend(["", "## Leave One Year Out", ""])
    lines.extend(pd.DataFrame(loo).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if rows:
        pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    raise SystemExit(main())
