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
import blend_keyk_tail_score_bin_exit_matrix as scorebin
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "scorebinboost_base_w0"
REGIME_RULES = tuple(rule for rule in regime_filter.RULES if rule[0] != "none")


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), args.base_variant)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), args.base_variant)
    if not base_curves or not base_summary:
        raise ValueError(f"missing base variant in entry matrix: {args.base_variant}")
    trades = scorebin._read_tail_trades(Path(args.tail_trades), scorebin.TAIL_VARIANTS)
    scored = scorebin._attach_scores(trades, Path(args.scores), args.score_lte)
    grouped = scorebin._group_by_event(scored)
    selected = _selected_scorebin_trades(grouped, args)
    trade_sets = _trade_sets(selected, grouped, args)
    indexes = regime_filter._read_indexes(Path(args.data_root))
    enriched = _attach_trade_set_regime(trade_sets, indexes)
    prices = blend_tail._load_prices(Path(args.data_root), args.adjust, [t for rows in enriched.values() for side in rows.values() for t in side])
    rows = _run_matrix(base_curves, base_summary, enriched, prices, args)
    _write_outputs(out_dir, rows, enriched, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Regime boost matrix for score-bin conditional tail exits.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--base-variant", default=blend_tail.BASE)
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_scorebin_regime_boost_matrix")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rules", default="le24_time60_else_time120")
    p.add_argument("--boost-exit-overrides", default="")
    p.add_argument("--base-tail-weight", type=float, default=0.10)
    p.add_argument("--boost-weights", default="0.02,0.05,0.08,0.10")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _selected_scorebin_trades(grouped: dict[tuple[str, str], dict[str, dict[str, Any]]], args) -> dict[str, list[dict[str, Any]]]:
    return {rule: scorebin._selected_trades(grouped, rule) for rule in _items(args.scorebin_rules)}


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _trade_sets(selected, grouped, args) -> dict[str, dict[str, list[dict[str, Any]]]]:
    out = {rule: {"tail": rows, "boost": rows} for rule, rows in selected.items()}
    for rule in _items(args.scorebin_rules):
        for override in _items(args.boost_exit_overrides):
            key = f"{rule}__boostexit_{override}"
            out[key] = {"tail": selected[rule], "boost": _override_trades(grouped, rule, override)}
    return out


def _override_trades(grouped, rule: str, override: str) -> list[dict[str, Any]]:
    rows = []
    for variants in grouped.values():
        score = float(next(iter(variants.values()))["score"])
        if scorebin._choose_variant(score, rule) and override in variants:
            rows.append(variants[override])
    return rows


def _attach_trade_set_regime(trade_sets, indexes) -> dict[str, dict[str, list[dict[str, Any]]]]:
    return {
        rule: {side: regime_filter._attach_regime(rows, indexes) for side, rows in sides.items()}
        for rule, sides in trade_sets.items()
    }


def _run_matrix(base_curves, base_summary, trades_by_rule, prices, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        rows.append(_row(BASE_VARIANT, window, start, end, _base_series(base), base_summary[window], 0, 0, 0.0, 0.0))
    for scorebin_rule, trade_set in sorted(trades_by_rule.items()):
        trades = trade_set["tail"]
        boost_source = trade_set["boost"]
        for regime_name, tokens in REGIME_RULES:
            boost_trades = [trade for trade in boost_source if regime_filter._passes(trade, tokens)]
            for boost_weight in blend_tail._weights(args.boost_weights):
                variant = _variant(scorebin_rule, regime_name, args.base_tail_weight, boost_weight)
                for window, base in sorted(base_curves.items()):
                    start, end = base_summary[window]["start"], base_summary[window]["end"]
                    _, tail_series, tail_count = blend_tail._tail_curve(base, trades, prices, start, end, args)
                    _, boost_series, boost_count = blend_tail._tail_curve(base, boost_trades, prices, start, end, args)
                    series = _blend_boost(base, tail_series, boost_series, args.base_tail_weight, boost_weight)
                    rows.append(_row(variant, window, start, end, series, base_summary[window], tail_count, boost_count, args.base_tail_weight, boost_weight))
    return rows


def _base_series(base_points) -> np.ndarray:
    return np.array([float(p["equity"]) for p in base_points if p["point"] != "start"], dtype=float)


def _blend_boost(base_points, tail_series: np.ndarray, boost_series: np.ndarray, tail_weight: float, boost_weight: float) -> np.ndarray:
    base = _base_series(base_points)
    return base * (1 - tail_weight - boost_weight) + tail_series * tail_weight + boost_series * boost_weight


def _row(variant: str, window: str, start: str, end: str, series: np.ndarray, base, tail_count: int, boost_count: int, tail_weight: float, boost_weight: float) -> dict[str, Any]:
    return {
        "variant": variant, "window": window, "start": start, "end": end,
        "tail_weight": tail_weight, "boost_weight": boost_weight,
        "total_return": float(series[-1] - 1.0), "max_drawdown": blend_tail._max_drawdown(series),
        "sharpe_ratio": blend_tail._sharpe(series), "base_trades": base["trades"],
        "tail_trades": tail_count, "boost_trades": boost_count,
        "total_trades": int(base["trades"]) + tail_count + boost_count,
    }


def _variant(scorebin_rule: str, regime_rule: str, tail_weight: float, boost_weight: float) -> str:
    return f"scorebinboost_{scorebin_rule}_{regime_rule}_tail{int(tail_weight * 100)}_plus{int(boost_weight * 100)}"


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], trades_by_rule, args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = regime_filter._yearly_aggregates(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    feature_matrix._write_csv(out_dir / "tail_regime_features.csv", _feature_export(trades_by_rule))
    (out_dir / "summary.json").write_text(
        json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_recommendation(out_dir / "recommendation.md", scoped, yearly)


def _feature_export(trades_by_rule) -> list[dict[str, Any]]:
    keys = ["code", "buy_signal_date", "variant", "return", "score", "sh000300_ret60", "sh000905_ret60", "sz399006_ret60"]
    rows = []
    for rule, sides in trades_by_rule.items():
        for side, trades in sides.items():
            rows.extend({"scorebin_rule": rule, "sleeve_side": side, **{key: row.get(key, "") for key in keys}} for row in trades)
    return rows


def _write_recommendation(path: Path, scoped: list[dict[str, Any]], yearly: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(scoped)
    yf = pd.DataFrame(yearly)
    clean = df[df["scope"].eq("clean_pre_2025") & ~df["variant"].eq(BASE_VARIANT)].copy()
    ranked = clean.sort_values(["window_profit_factor", "avg_return", "worst_drawdown"], ascending=[False, False, True])
    weak = yf[yf["scope"].eq("start_year_2021")].sort_values("window_profit_factor", ascending=False)
    robust = ranked[ranked["worst_drawdown"].le(0.045) & ranked["window_profit_factor"].ge(3.5)]
    lines = ["# KeyK Tail Score-Bin Regime Boost Matrix", "", "## Decision", ""]
    best = ranked.iloc[0]
    lines.append(f"- Best clean candidate: `{best['variant']}` PF {best['window_profit_factor']:.2f}, avg {best['avg_return']:.2%}, DD {best['worst_drawdown']:.2%}.")
    if not weak.empty:
        top = weak.iloc[0]
        lines.append(f"- Best start-year 2021 candidate: `{top['variant']}` PF {top['window_profit_factor']:.2f}, avg {top['avg_return']:.2%}, DD {top['worst_drawdown']:.2%}.")
    lines.extend(["", "## Best Clean Pre-2025", ""])
    lines.extend(ranked.head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## Start-Year 2021", ""])
    lines.extend(weak.head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## Robust Clean Candidates", ""])
    lines.extend(robust.head(12).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
