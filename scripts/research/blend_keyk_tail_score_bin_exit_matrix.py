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


BASE_VARIANT = "scorebin_base_w0"
TAIL_VARIANTS = (
    "time30", "time60", "time120", "stop5_time60", "stop5_time120",
    "tp20_stop5_time60", "tp30_stop5_time120", "tp50_stop8_time120",
)
RULES = (
    "all_time120",
    "le24_skip_else_time120",
    "le24_time60_else_time120",
    "le24_time30_else_time120",
    "all_stop5_time120",
    "le24_stop5_time60_else_time120",
    "le24_stop5_time120_else_time120",
    "le24_tp20s5_time60_else_time120",
    "le24_tp30s5_time120_else_time120",
    "le24_tp50s8_else_time120",
    "le20_skip_20p24_time60_else_time120",
)


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    trades = _read_tail_trades(Path(args.tail_trades), TAIL_VARIANTS)
    scored = _attach_scores(trades, Path(args.scores), args.score_lte)
    rows = _run_matrix(base_curves, base_summary, scored, args)
    _write_outputs(out_dir, rows, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Score-bin conditional exit matrix for key_k tail sleeve.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_score_bin_exit_matrix")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--tail-weights", default="0.05,0.10,0.15")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _read_tail_trades(path: Path, variants: tuple[str, ...]) -> list[dict[str, Any]]:
    wanted = set(variants)
    out = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["variant"] not in wanted:
                continue
            item: dict[str, Any] = dict(row)
            item["return"] = float(row["return"])
            item["buy_price"] = float(row["buy_price"])
            item["sell_price"] = float(row["sell_price"])
            item["holding_days"] = int(float(row["holding_days"]))
            out.append(item)
    return out


def _attach_scores(trades: list[dict[str, Any]], scores: Path, threshold: float) -> list[dict[str, Any]]:
    score_map = _score_map(scores)
    out = []
    for trade in trades:
        score = score_map.get((trade["code"], trade["buy_signal_date"]))
        if score is not None and score <= threshold:
            out.append({**trade, "score": score})
    return out


def _score_map(path: Path) -> dict[tuple[str, str], float]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {(r["code"], r["date"]): float(r["score"]) for r in csv.DictReader(f)}


def _run_matrix(base_curves, base_summary, trades, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    grouped = _group_by_event(trades)
    selected_by_rule = {rule: _selected_trades(grouped, rule) for rule in RULES}
    prices = blend_tail._load_prices(Path(args.data_root), args.adjust, [t for rows_ in selected_by_rule.values() for t in rows_])
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        base_series = np.array([float(p["equity"]) for p in base if p["point"] != "start"], dtype=float)
        rows.append(blend_tail._row(BASE_VARIANT, window, start, end, base_series, base_summary[window], 0, 0.0))
    for rule, rule_trades in selected_by_rule.items():
        for weight in blend_tail._weights(args.tail_weights):
            variant = f"scorebin_{rule}_w{int(weight * 100)}"
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                tail_points, tail_series, tail_count = blend_tail._tail_curve(base, rule_trades, prices, start, end, args)
                _, series = blend_tail._blend(base, tail_points, tail_series, weight)
                rows.append(blend_tail._row(variant, window, start, end, series, base_summary[window], tail_count, weight))
    return rows


def _group_by_event(trades: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, dict[str, Any]]]:
    out: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    for trade in trades:
        out.setdefault((trade["code"], trade["buy_signal_date"]), {})[trade["variant"]] = trade
    return out


def _selected_trades(grouped: dict[tuple[str, str], dict[str, dict[str, Any]]], rule: str) -> list[dict[str, Any]]:
    selected = []
    for variants in grouped.values():
        chosen = _choose_variant(float(next(iter(variants.values()))["score"]), rule)
        if chosen and chosen in variants:
            selected.append(variants[chosen])
    return selected


def _choose_variant(score: float, rule: str) -> str | None:
    if rule == "all_time120":
        return "time120"
    if rule == "le24_skip_else_time120":
        return None if score <= 24 else "time120"
    if rule == "le24_time60_else_time120":
        return "time60" if score <= 24 else "time120"
    if rule == "le24_time30_else_time120":
        return "time30" if score <= 24 else "time120"
    if rule == "all_stop5_time120":
        return "stop5_time120"
    if rule == "le24_stop5_time60_else_time120":
        return "stop5_time60" if score <= 24 else "time120"
    if rule == "le24_stop5_time120_else_time120":
        return "stop5_time120" if score <= 24 else "time120"
    if rule == "le24_tp20s5_time60_else_time120":
        return "tp20_stop5_time60" if score <= 24 else "time120"
    if rule == "le24_tp30s5_time120_else_time120":
        return "tp30_stop5_time120" if score <= 24 else "time120"
    if rule == "le24_tp50s8_else_time120":
        return "tp50_stop8_time120" if score <= 24 else "time120"
    if rule == "le20_skip_20p24_time60_else_time120":
        return None if score <= 20 else ("time60" if score <= 24 else "time120")
    raise ValueError(f"unknown rule: {rule}")


def _year_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({str(r["start"])[:4] for r in rows}):
        subset = [r for r in rows if str(r["start"]).startswith(year)]
        out.extend({"scope": f"start_year_{year}", **row} for row in feature_matrix._aggregate(subset))
    return out


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], args) -> None:
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    scoped = tail_guard._scoped_aggregates(rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", _year_summary(rows))
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_recommendation(out_dir / "recommendation.md", scoped)


def _write_recommendation(path: Path, scoped: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(scoped)
    clean = df[df["scope"].eq("clean_pre_2025") & ~df["variant"].eq(BASE_VARIANT)].copy()
    ranked = clean.sort_values(["window_profit_factor", "avg_return"], ascending=[False, False]).head(12)
    lines = ["# KeyK Tail Score-Bin Exit Matrix", "", "## Best Clean Pre-2025", ""]
    lines.extend(ranked.to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
