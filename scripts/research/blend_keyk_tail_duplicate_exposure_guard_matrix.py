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


RULES = ("none", "skip_addon_if_boosted", "skip_boost_if_addon", "skip_overlap_overlays")


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = loss_audit._variant_spec(args.variant)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    tail_trades, addons, boost_trades, prices = _trade_sets(spec, args)
    rows = _run_matrix(base_curves, base_summary, tail_trades, addons, boost_trades, prices, spec, args)
    _write_outputs(out_dir, rows, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Test duplicate-code exposure guards for KeyK addboost sleeves.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_duplicate_exposure_guard_matrix")
    p.add_argument("--variant", default="addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost5")
    p.add_argument("--base-weights", default="0.25,0.35")
    p.add_argument("--guard-rule", default="amount_lte33_if_zz500_ret60_ge5")
    p.add_argument("--duplicate-rules", default="none,skip_addon_if_boosted,skip_boost_if_addon,skip_overlap_overlays")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--regime-rule", default="zz500_ret60_ge0")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _trade_sets(spec: dict[str, Any], args):
    scored = tail_guard._enrich_trades(follow_exit._selected_trades(args), Path(args.scores), Path(args.data_root), args.adjust)
    tail_trades = regime_filter._attach_regime(scored, regime_filter._read_indexes(Path(args.data_root)))
    rules = dict(base_cash._guard_specs(args.guard_rule))[args.guard_rule]
    filtered = [trade for trade in tail_trades if amount_guard.passes(trade, args.guard_rule, rules)]
    prices = follow_exit._load_prices(Path(args.data_root), args.adjust, filtered)
    addons = follow_addon._trade_sets(filtered, prices, [(spec["addon_rule"], spec["observe_days"], spec["min_gain"])])[spec["addon_rule"]]
    return filtered, addons, addboost._boost_trades(filtered, args), prices


def _run_matrix(base_curves, base_summary, tail_trades, addons, boost_trades, prices, spec, args) -> list[dict[str, Any]]:
    rows = []
    for rule in _items(args.duplicate_rules):
        guarded_addons, guarded_boosts = _apply_duplicate_rule(rule, addons, boost_trades)
        for base_weight in blend_tail._weights(args.base_weights):
            variant = _variant(rule, spec, base_weight)
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                _, tail_series, tail_count = blend_tail._tail_curve(base, tail_trades, prices, start, end, args)
                _, addon_series, addon_count = blend_tail._tail_curve(base, guarded_addons, prices, start, end, args)
                _, boost_series, boost_count = blend_tail._tail_curve(base, guarded_boosts, prices, start, end, args)
                series = _blend(base, tail_series, addon_series, boost_series, spec, base_weight)
                rows.append(_row(variant, window, start, end, series, base_summary[window], spec, base_weight, rule, tail_count, addon_count, boost_count))
    return rows


def _apply_duplicate_rule(rule: str, addons, boosts) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if rule not in RULES:
        raise ValueError(f"unknown duplicate rule: {rule}")
    addon_keys = {_event_key(row) for row in addons}
    boost_keys = {_event_key(row) for row in boosts}
    if rule == "skip_addon_if_boosted":
        return [row for row in addons if _event_key(row) not in boost_keys], boosts
    if rule == "skip_boost_if_addon":
        return addons, [row for row in boosts if _event_key(row) not in addon_keys]
    if rule == "skip_overlap_overlays":
        return [row for row in addons if _event_key(row) not in boost_keys], [row for row in boosts if _event_key(row) not in addon_keys]
    return addons, boosts


def _event_key(row: dict[str, Any]) -> tuple[str, str]:
    return str(row["code"]), str(row.get("source_buy_date") or row["buy_date"])


def _blend(base_points, tail_series, addon_series, boost_series, spec, base_weight: float) -> np.ndarray:
    cash = 1.0 - base_weight - spec["tail_weight"] - spec["addon_weight"] - spec["boost_weight"]
    if cash < -1e-12:
        raise ValueError("weights exceed 100%")
    return addboost._base_series(base_points) * base_weight + tail_series * spec["tail_weight"] + addon_series * spec["addon_weight"] + boost_series * spec["boost_weight"] + max(cash, 0.0)


def _row(variant: str, window: str, start: str, end: str, series: np.ndarray, base, spec, base_weight: float, duplicate_rule: str, tail_count: int, addon_count: int, boost_count: int) -> dict[str, Any]:
    return {"variant": variant, "window": window, "start": start, "end": end, "duplicate_rule": duplicate_rule, "base_weight": base_weight, "tail_weight": spec["tail_weight"], "addon_weight": spec["addon_weight"], "boost_weight": spec["boost_weight"], "cash_weight": 1.0 - base_weight - spec["tail_weight"] - spec["addon_weight"] - spec["boost_weight"], "total_return": float(series[-1] - 1.0), "max_drawdown": blend_tail._max_drawdown(series), "sharpe_ratio": blend_tail._sharpe(series), "base_trades": base["trades"], "tail_trades": tail_count, "addon_trades": addon_count, "boost_trades": boost_count, "total_trades": int(base["trades"]) + tail_count + addon_count + boost_count}


def _variant(rule: str, spec: dict[str, Any], base_weight: float) -> str:
    return f"dupguard_{rule}_{spec['addon_rule']}_{spec['regime_rule']}_tail{int(spec['tail_weight'] * 100)}_add{int(spec['addon_weight'] * 100)}_boost{int(spec['boost_weight'] * 100)}_base{int(base_weight * 100)}"


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _write_outputs(out_dir: Path, rows, args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    (out_dir / "summary.json").write_text(json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": len(rows)}, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", scoped)


def _write_readme(path: Path, scoped) -> None:
    df = pd.DataFrame(scoped)
    all_rows = df[df["scope"].eq("all")].sort_values(["window_profit_factor", "avg_return"], ascending=False)
    clean = df[df["scope"].eq("clean_pre_2025")].sort_values(["window_profit_factor", "avg_return"], ascending=False)
    lines = ["# KeyK Duplicate Exposure Guard Matrix", "", "## All Windows", ""]
    lines.extend(all_rows.to_markdown(index=False).splitlines())
    lines.extend(["", "## Clean Pre-2025", ""])
    lines.extend(clean.to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
