from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blend_keyk_reclaim2_filtered_tail as blend_tail
import blend_keyk_tail_guard_matrix as tail_guard
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "scoreexit_base_w0"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    trades = _read_tail_trades(Path(args.tail_trades), _items(args.tail_variants))
    scored = _attach_scores(trades, Path(args.scores), args.score_lte)
    prices = blend_tail._load_prices(Path(args.data_root), args.adjust, scored)
    rows = _run_matrix(base_curves, base_summary, scored, prices, args)
    _write_outputs(out_dir, rows, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Exit matrix for score-filtered key_k tail sleeve.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_score_exit_matrix")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--tail-weights", default="0.05,0.10,0.15")
    p.add_argument("--tail-variants", default="time30,time60,time120,stop5_time120,tp50_stop8_time120,trail30dd12_stop5_time120")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _read_tail_trades(path: Path, variants: list[str]) -> list[dict[str, Any]]:
    wanted = set(variants)
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["variant"] not in wanted:
                continue
            typed: dict[str, Any] = dict(row)
            for key in ("buy_price", "sell_price", "return"):
                typed[key] = float(row[key])
            typed["holding_days"] = int(float(row["holding_days"]))
            rows.append(typed)
    return rows


def _attach_scores(trades: list[dict[str, Any]], scores: Path, threshold: float) -> list[dict[str, Any]]:
    score_map = _score_map(scores)
    out = []
    for trade in trades:
        score = score_map.get((str(trade["code"]), str(trade["buy_signal_date"])))
        if score is not None and score <= threshold:
            out.append({**trade, "score": score})
    return out


def _score_map(path: Path) -> dict[tuple[str, str], float]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {(r["code"], r["date"]): float(r["score"]) for r in csv.DictReader(f)}


def _run_matrix(base_curves, base_summary, trades, prices, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        series = np.array([float(p["equity"]) for p in base if p["point"] != "start"], dtype=float)
        rows.append(blend_tail._row(BASE_VARIANT, window, start, end, series, base_summary[window], 0, 0.0))
    for tail_variant, variant_trades in _by_tail_variant(trades).items():
        for weight in blend_tail._weights(args.tail_weights):
            variant = _variant(args.score_lte, tail_variant, weight)
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                tail_points, tail_series, tail_count = blend_tail._tail_curve(base, variant_trades, prices, start, end, args)
                _, series = blend_tail._blend(base, tail_points, tail_series, weight)
                rows.append(blend_tail._row(variant, window, start, end, series, base_summary[window], tail_count, weight))
    return rows


def _by_tail_variant(trades: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for trade in trades:
        out.setdefault(str(trade["variant"]), []).append(trade)
    return out


def _variant(score_lte: float, tail_variant: str, weight: float) -> str:
    score = str(score_lte).replace(".", "p").rstrip("0").rstrip("p")
    return f"score_lte{score}_{tail_variant}_w{int(weight * 100)}"


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], args) -> None:
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    scoped = tail_guard._scoped_aggregates(rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    (out_dir / "summary.json").write_text(
        json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_recommendation(out_dir / "recommendation.md", scoped)


def _write_recommendation(path: Path, scoped: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(scoped)
    clean = df[df["scope"].eq("clean_pre_2025") & ~df["variant"].eq(BASE_VARIANT)].copy()
    ranked = clean.sort_values(["window_profit_factor", "avg_return", "worst_return"], ascending=[False, False, False])
    robust = clean[
        clean["worst_return"].ge(-0.03) & clean["worst_drawdown"].le(0.04) & clean["window_profit_factor"].ge(2.5)
    ].sort_values(["avg_return", "window_profit_factor"], ascending=False)
    choice = (robust if not robust.empty else ranked).iloc[0]
    all_choice = _lookup(df, "all", choice["variant"])
    stress_choice = _lookup(df, "stress_2022_2023", choice["variant"])
    lines = [
        "# KeyK Tail Score Exit Matrix", "",
        "## Decision", "",
        f"- Best robust candidate: `{choice['variant']}` clean pre-2025 PF {choice['window_profit_factor']:.2f}, "
        f"avg {choice['avg_return']:.2%}, worst {choice['worst_return']:.2%}, DD {choice['worst_drawdown']:.2%}.",
        f"- Full sample PF {all_choice['window_profit_factor']:.2f}, payoff {all_choice['payoff_ratio']:.2f}, avg {all_choice['avg_return']:.2%}.",
        f"- Stress 2022-2023 PF {stress_choice['window_profit_factor']:.2f}.",
        "", "## Best Clean Pre-2025", "",
    ]
    lines.extend(ranked.head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## Robust Candidates", ""])
    lines.extend((robust if not robust.empty else ranked.head(0)).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _lookup(df: pd.DataFrame, scope: str, variant: str) -> pd.Series:
    return df[df["scope"].eq(scope) & df["variant"].eq(variant)].iloc[0]


if __name__ == "__main__":
    raise SystemExit(main())
