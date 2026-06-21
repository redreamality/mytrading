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
import analyze_keyk_tail_addon_boost_loss_windows as loss_audit
import blend_keyk_reclaim2_filtered_tail as blend_tail
import blend_keyk_tail_addon_boost_matrix as addboost
import blend_keyk_tail_addon_boost_base_cash_matrix as base_cash
import blend_keyk_tail_followthrough_addon_matrix as follow_addon
import blend_keyk_tail_followthrough_exit_matrix as follow_exit
import blend_keyk_tail_guard_matrix as tail_guard
import blend_keyk_tail_regime_filter_matrix as regime_filter
import keyk_tail_amount_guard_rules as amount_guard
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "qboost_ref_default"
QUALITY_RULES = {
    "raw_gte2": {"raw_count": (">=", 2.0)},
    "score_lte28": {"score": ("<=", 28.0)},
    "score_lte24": {"score": ("<=", 24.0)},
}


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = loss_audit._variant_spec(args.variant)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    scored = tail_guard._enrich_trades(follow_exit._selected_trades(args), Path(args.scores), Path(args.data_root), args.adjust)
    tail_trades = regime_filter._attach_regime(scored, regime_filter._read_indexes(Path(args.data_root)))
    prices = follow_exit._load_prices(Path(args.data_root), args.adjust, tail_trades)
    rows, counts = _run_matrix(base_curves, base_summary, tail_trades, prices, spec, args)
    _write_outputs(out_dir, rows, counts, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Quality-event cash boost for KeyK cond-guard base-cash candidate.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_quality_boost_base_cash_matrix")
    p.add_argument("--variant", default="addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost5")
    p.add_argument("--base-weight", type=float, default=0.25)
    p.add_argument("--guard-rule", default="amount_lte33_if_zz500_ret60_ge5")
    p.add_argument("--quality-rules", default="raw_gte2,score_lte28,score_lte24")
    p.add_argument("--quality-sources", default="tail,addon,both")
    p.add_argument("--quality-weights", default="0.02,0.05")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--regime-rule", default="zz500_ret60_ge0")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _run_matrix(base_curves, base_summary, tail_trades, prices, spec, args) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    guard_rules = dict(base_cash._guard_specs(args.guard_rule))[args.guard_rule]
    filtered = [trade for trade in tail_trades if amount_guard.passes(trade, args.guard_rule, guard_rules)]
    addons = follow_addon._trade_sets(filtered, prices, [(spec["addon_rule"], spec["observe_days"], spec["min_gain"])])[spec["addon_rule"]]
    boost_trades = addboost._boost_trades(filtered, args)
    rows = _default_rows(base_curves, base_summary, filtered, addons, boost_trades, prices, spec, args)
    counts = []
    for rule_name in _items(args.quality_rules):
        rules = QUALITY_RULES[rule_name]
        for source in _items(args.quality_sources):
            quality = _quality_trades(source, filtered, addons, rules)
            counts.append({"quality_rule": rule_name, "quality_source": source, "quality_trades": len(quality)})
            for weight in blend_tail._weights(args.quality_weights):
                rows.extend(_quality_rows(base_curves, base_summary, filtered, addons, boost_trades, quality, prices, spec, args, rule_name, source, weight))
    return rows, counts


def _default_rows(base_curves, base_summary, tail_trades, addons, boost_trades, prices, spec, args) -> list[dict[str, Any]]:
    rows = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        _, tail_series, tail_count = blend_tail._tail_curve(base, tail_trades, prices, start, end, args)
        _, addon_series, addon_count = blend_tail._tail_curve(base, addons, prices, start, end, args)
        _, boost_series, boost_count = blend_tail._tail_curve(base, boost_trades, prices, start, end, args)
        series = _blend(base, tail_series, addon_series, boost_series, boost_series, spec, args.base_weight, 0.0)
        rows.append(_row(BASE_VARIANT, window, start, end, series, base_summary[window], spec, args.base_weight, 0.0, tail_count, addon_count, boost_count, 0))
    return rows


def _quality_rows(base_curves, base_summary, tail_trades, addons, boost_trades, quality, prices, spec, args, rule_name: str, source: str, weight: float):
    rows = []
    variant = _variant(rule_name, source, weight, args.base_weight)
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        _, tail_series, tail_count = blend_tail._tail_curve(base, tail_trades, prices, start, end, args)
        _, addon_series, addon_count = blend_tail._tail_curve(base, addons, prices, start, end, args)
        _, boost_series, boost_count = blend_tail._tail_curve(base, boost_trades, prices, start, end, args)
        _, quality_series, quality_count = blend_tail._tail_curve(base, quality, prices, start, end, args)
        series = _blend(base, tail_series, addon_series, boost_series, quality_series, spec, args.base_weight, weight)
        rows.append(_row(variant, window, start, end, series, base_summary[window], spec, args.base_weight, weight, tail_count, addon_count, boost_count, quality_count))
    return rows


def _quality_trades(source: str, tail_trades, addons, rules: dict[str, tuple[str, float]]) -> list[dict[str, Any]]:
    tail = [trade for trade in tail_trades if _passes(trade, rules)]
    addon = [trade for trade in addons if _passes(trade, rules)]
    if source == "tail":
        return tail
    if source == "addon":
        return addon
    if source == "both":
        return tail + addon
    raise ValueError(f"unknown quality source: {source}")


def _passes(row: dict[str, Any], rules: dict[str, tuple[str, float]]) -> bool:
    for key, (op, threshold) in rules.items():
        value = row.get(key)
        if value is None or pd.isna(value):
            return False
        if op == "<=" and not float(value) <= threshold:
            return False
        if op == ">=" and not float(value) >= threshold:
            return False
    return True


def _blend(base_points, tail_series, addon_series, boost_series, quality_series, spec, base_weight: float, quality_weight: float) -> np.ndarray:
    cash = 1.0 - base_weight - spec["tail_weight"] - spec["addon_weight"] - spec["boost_weight"] - quality_weight
    if cash < -1e-12:
        raise ValueError("weights exceed 100%")
    return addboost._base_series(base_points) * base_weight + tail_series * spec["tail_weight"] + addon_series * spec["addon_weight"] + boost_series * spec["boost_weight"] + quality_series * quality_weight + max(cash, 0.0)


def _row(variant: str, window: str, start: str, end: str, series: np.ndarray, base, spec, base_weight: float, quality_weight: float, tail_count: int, addon_count: int, boost_count: int, quality_count: int) -> dict[str, Any]:
    return {"variant": variant, "window": window, "start": start, "end": end, "base_weight": base_weight, "tail_weight": spec["tail_weight"], "addon_weight": spec["addon_weight"], "boost_weight": spec["boost_weight"], "quality_weight": quality_weight, "cash_weight": 1.0 - base_weight - spec["tail_weight"] - spec["addon_weight"] - spec["boost_weight"] - quality_weight, "total_return": float(series[-1] - 1.0), "max_drawdown": blend_tail._max_drawdown(series), "sharpe_ratio": blend_tail._sharpe(series), "base_trades": base["trades"], "tail_trades": tail_count, "addon_trades": addon_count, "boost_trades": boost_count, "quality_trades": quality_count, "total_trades": int(base["trades"]) + tail_count + addon_count + boost_count + quality_count}


def _variant(rule: str, source: str, quality_weight: float, base_weight: float) -> str:
    return f"qboost_{rule}_{source}_q{int(quality_weight * 100)}_base{int(base_weight * 100)}"


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _year_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({str(row["start"])[:4] for row in rows}):
        out.extend({"scope": f"start_year_{year}", **row} for row in feature_matrix._aggregate([r for r in rows if str(r["start"]).startswith(year)]))
    return out


def _write_outputs(out_dir: Path, rows, counts, args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = _year_summary(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    feature_matrix._write_csv(out_dir / "quality_counts.csv", counts)
    (out_dir / "summary.json").write_text(json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": len(rows)}, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", scoped, yearly)


def _write_readme(path: Path, scoped, yearly) -> None:
    df, yf = pd.DataFrame(scoped), pd.DataFrame(yearly)
    clean = df[df["scope"].eq("clean_pre_2025")].sort_values(["window_profit_factor", "avg_return"], ascending=False)
    weak = yf[yf["scope"].eq("start_year_2023")].sort_values("window_profit_factor", ascending=False)
    lines = ["# KeyK Tail Quality Boost Base Cash Matrix", "", "## Best Clean Pre-2025", ""]
    lines.extend(clean.head(15).to_markdown(index=False).splitlines())
    lines.extend(["", "## Start-Year 2023", ""])
    lines.extend(weak.head(15).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
