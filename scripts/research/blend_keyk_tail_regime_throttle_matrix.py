from __future__ import annotations

import argparse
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
import blend_keyk_tail_regime_filter_matrix as regime_filter
import blend_keyk_tail_score_exit_matrix as score_exit
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "throttle_base_w0"
RULES = tuple(rule for rule in regime_filter.RULES if rule[0] != "none")


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    trades = score_exit._read_tail_trades(Path(args.tail_trades), [args.tail_variant])
    scored = score_exit._attach_scores(trades, Path(args.scores), args.score_lte)
    enriched = regime_filter._attach_regime(scored, regime_filter._read_indexes(Path(args.data_root)))
    prices = blend_tail._load_prices(Path(args.data_root), args.adjust, enriched)
    rows = _run_matrix(base_curves, base_summary, enriched, prices, args)
    _write_outputs(out_dir, rows, enriched, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Regime throttle matrix for score-filtered key_k tail sleeve.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_regime_throttle_matrix")
    p.add_argument("--tail-variant", default="time120")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--normal-weight", type=float, default=0.10)
    p.add_argument("--risk-weights", default="0,0.02,0.05")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _run_matrix(base_curves, base_summary, trades, prices, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        base_series = np.array([float(p["equity"]) for p in base if p["point"] != "start"], dtype=float)
        row = blend_tail._row(BASE_VARIANT, window, start, end, base_series, base_summary[window], 0, 0.0)
        rows.append({**row, "normal_weight": 0.0, "risk_weight": 0.0, "normal_trades": 0, "risk_trades": 0})
    for name, tokens in RULES:
        normal, risk = _split_trades(trades, tokens)
        for risk_weight in blend_tail._weights(args.risk_weights):
            variant = _variant(name, args.normal_weight, risk_weight)
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                points, normal_series, normal_count = blend_tail._tail_curve(base, normal, prices, start, end, args)
                _, risk_series, risk_count = blend_tail._tail_curve(base, risk, prices, start, end, args)
                _, series = _blend_throttle(base, normal_series, risk_series, args.normal_weight, risk_weight)
                rows.append(_row(variant, window, start, end, series, base_summary[window], normal_count, risk_count, args.normal_weight, risk_weight))
    return rows


def _split_trades(trades: list[dict[str, Any]], tokens: tuple[str, ...]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    normal = [trade for trade in trades if regime_filter._passes(trade, tokens)]
    risk = [trade for trade in trades if not regime_filter._passes(trade, tokens)]
    return normal, risk


def _blend_throttle(base_points, normal_series: np.ndarray, risk_series: np.ndarray, normal_weight: float, risk_weight: float):
    base = np.array([float(p["equity"]) for p in base_points if p["point"] != "start"], dtype=float)
    points = [{"date": p["date"], "point": p["point"]} for p in base_points if p["point"] != "start"]
    return points, base * (1 - normal_weight - risk_weight) + normal_series * normal_weight + risk_series * risk_weight


def _row(variant: str, window: str, start: str, end: str, series: np.ndarray, base, normal_count: int, risk_count: int, normal_weight: float, risk_weight: float) -> dict[str, Any]:
    return {
        "variant": variant, "window": window, "start": start, "end": end,
        "normal_weight": normal_weight, "risk_weight": risk_weight,
        "total_return": float(series[-1] - 1), "max_drawdown": blend_tail._max_drawdown(series),
        "sharpe_ratio": blend_tail._sharpe(series), "base_trades": base["trades"],
        "normal_trades": normal_count, "risk_trades": risk_count,
        "total_trades": int(base["trades"]) + normal_count + risk_count,
    }


def _variant(rule: str, normal_weight: float, risk_weight: float) -> str:
    return f"throttle_{rule}_normal{int(normal_weight * 100)}_risk{int(risk_weight * 100)}"


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], trades: list[dict[str, Any]], args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = regime_filter._yearly_aggregates(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    feature_matrix._write_csv(out_dir / "tail_regime_features.csv", regime_filter._feature_export(trades))
    (out_dir / "summary.json").write_text(
        json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_recommendation(out_dir / "recommendation.md", scoped, yearly)


def _write_recommendation(path: Path, scoped: list[dict[str, Any]], yearly: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(scoped)
    clean = df[df["scope"].eq("clean_pre_2025") & ~df["variant"].eq(BASE_VARIANT)].copy()
    ranked = clean.sort_values(["window_profit_factor", "avg_return", "worst_return"], ascending=[False, False, False])
    year2021 = pd.DataFrame(yearly)
    weak = year2021[year2021["scope"].eq("start_year_2021")].sort_values("window_profit_factor", ascending=False)
    choice = ranked.iloc[0]
    lines = ["# KeyK Tail Regime Throttle Matrix", "", "## Decision", ""]
    lines.append(
        f"- Best clean pre-2025 throttle: `{choice['variant']}` PF {choice['window_profit_factor']:.2f}, "
        f"avg {choice['avg_return']:.2%}, worst {choice['worst_return']:.2%}, DD {choice['worst_drawdown']:.2%}."
    )
    if not weak.empty:
        top = weak.iloc[0]
        lines.append(f"- Best start-year 2021 throttle: `{top['variant']}` PF {top['window_profit_factor']:.2f}, avg {top['avg_return']:.2%}.")
    lines.extend(["", "## Best Clean Pre-2025", ""])
    lines.extend(ranked.head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## Start-Year 2021", ""])
    lines.extend(weak.head(12).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
