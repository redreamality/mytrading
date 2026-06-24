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
import blend_keyk_tail_followthrough_addon_matrix as follow_addon
import blend_keyk_tail_followthrough_exit_matrix as follow_exit
import blend_keyk_tail_guard_matrix as tail_guard
import blend_keyk_tail_regime_filter_matrix as regime_filter
import keyk_tail_amount_guard_rules as amount_guard
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "cashbase_base_w0"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = loss_audit._variant_spec(args.variant)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    scored_trades = tail_guard._enrich_trades(follow_exit._selected_trades(args), Path(args.scores), Path(args.data_root), args.adjust)
    tail_trades = regime_filter._attach_regime(scored_trades, regime_filter._read_indexes(Path(args.data_root)))
    prices = follow_exit._load_prices(Path(args.data_root), args.adjust, tail_trades)
    guarded = _guarded_trade_sets(tail_trades, prices, spec, args)
    rows = _run_matrix(base_curves, base_summary, guarded, prices, spec, args)
    _write_outputs(out_dir, rows, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Cash-throttle base weight for KeyK addboost candidates.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_addon_boost_base_cash_matrix")
    p.add_argument("--variant", default="addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost5")
    p.add_argument("--base-weights", default="0.55,0.60,0.65,0.70,0.75,0.77")
    p.add_argument("--guard-rules", default="all")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--regime-rule", default="zz500_ret60_ge0")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _guarded_trade_sets(tail_trades, prices, spec: dict[str, Any], args) -> list[tuple[str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]]:
    out = []
    for guard, rules in _guard_specs(args.guard_rules):
        filtered = [trade for trade in tail_trades if amount_guard.passes(trade, guard, rules)]
        addons = follow_addon._trade_sets(filtered, prices, [(spec["addon_rule"], spec["observe_days"], spec["min_gain"])])
        out.append((guard, filtered, addons[spec["addon_rule"]], addboost._boost_trades(filtered, args)))
    return out


def _guard_specs(raw: str) -> list[tuple[str, dict[str, tuple[str, float]]]]:
    return amount_guard.guard_specs(raw)


def _run_matrix(base_curves, base_summary, guarded_trades, prices, spec, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        base_series = addboost._base_series(base)
        rows.append(_row(BASE_VARIANT, window, start, end, base_series, base_summary[window], spec, 1.0, 0, "none", 0, 0, 0))
    for guard, tail_trades, addon_trades, boost_trades in guarded_trades:
        for base_weight in blend_tail._weights(args.base_weights):
            cash_weight = _cash_weight(base_weight, spec)
            variant = _variant(spec, base_weight, guard)
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                _, tail_series, tail_count = blend_tail._tail_curve(base, tail_trades, prices, start, end, args)
                _, addon_series, addon_count = blend_tail._tail_curve(base, addon_trades, prices, start, end, args)
                _, boost_series, boost_count = blend_tail._tail_curve(base, boost_trades, prices, start, end, args)
                series = _blend_cash(base, tail_series, addon_series, boost_series, spec, base_weight)
                rows.append(_row(variant, window, start, end, series, base_summary[window], spec, base_weight, cash_weight, guard, tail_count, addon_count, boost_count))
    return rows


def _cash_weight(base_weight: float, spec: dict[str, Any]) -> float:
    cash = 1.0 - base_weight - spec["tail_weight"] - spec["addon_weight"] - spec["boost_weight"]
    if cash < -1e-12:
        raise ValueError("base + tail + addon + boost weights exceed 100%")
    return max(0.0, cash)


def _blend_cash(base_points, tail_series, addon_series, boost_series, spec: dict[str, Any], base_weight: float) -> np.ndarray:
    cash = _cash_weight(base_weight, spec)
    return (
        addboost._base_series(base_points) * base_weight
        + tail_series * spec["tail_weight"]
        + addon_series * spec["addon_weight"]
        + boost_series * spec["boost_weight"]
        + cash
    )


def _row(variant: str, window: str, start: str, end: str, series: np.ndarray, base, spec: dict[str, Any], base_weight: float, cash_weight: float, guard_rule: str, tail_count: int, addon_count: int, boost_count: int = 0) -> dict[str, Any]:
    return {
        "variant": variant, "window": window, "start": start, "end": end,
        "guard_rule": guard_rule,
        "base_weight": base_weight, "tail_weight": spec["tail_weight"], "addon_weight": spec["addon_weight"],
        "boost_weight": spec["boost_weight"], "cash_weight": cash_weight,
        "total_return": float(series[-1] - 1.0), "max_drawdown": blend_tail._max_drawdown(series),
        "sharpe_ratio": blend_tail._sharpe(series), "base_trades": base["trades"],
        "tail_trades": tail_count, "addon_trades": addon_count, "boost_trades": boost_count,
        "total_trades": int(base["trades"]) + tail_count + addon_count + boost_count,
    }


def _variant(spec: dict[str, Any], base_weight: float, guard_rule: str = "all") -> str:
    stem = f"{spec['addon_rule']}_{spec['regime_rule']}_tail{int(spec['tail_weight'] * 100)}_add{int(spec['addon_weight'] * 100)}_boost{int(spec['boost_weight'] * 100)}_base{int(round(base_weight * 100))}"
    return f"cashbase_{stem}" if guard_rule == "all" else f"cashbaseguard_{guard_rule}_{stem}"


def _year_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({str(row["start"])[:4] for row in rows}):
        subset = [row for row in rows if str(row["start"]).startswith(year)]
        out.extend({"scope": f"start_year_{year}", **row} for row in feature_matrix._aggregate(subset))
    return out


def _write_outputs(out_dir: Path, rows, args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = _year_summary(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    (out_dir / "summary.json").write_text(json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_recommendation(out_dir / "recommendation.md", scoped, yearly)


def _write_recommendation(path: Path, scoped, yearly) -> None:
    df, yf = pd.DataFrame(scoped), pd.DataFrame(yearly)
    clean = df[df["scope"].eq("clean_pre_2025") & df["variant"].str.startswith("cashbase")]
    ranked = clean.sort_values(["window_profit_factor", "payoff_ratio", "worst_drawdown"], ascending=[False, False, True])
    weak = yf[yf["scope"].eq("start_year_2021") & yf["variant"].str.startswith("cashbase")].sort_values("window_profit_factor", ascending=False)
    lines = ["# KeyK AddBoost Base Cash Matrix", "", "## Decision", ""]
    best = ranked.iloc[0]
    lines.append(f"- Best clean: `{best['variant']}` PF {best['window_profit_factor']:.2f}, payoff {best['payoff_ratio']:.2f}, avg {best['avg_return']:.2%}, DD {best['worst_drawdown']:.2%}.")
    if not weak.empty:
        row = weak.iloc[0]
        lines.append(f"- Best 2021 bucket: `{row['variant']}` PF {row['window_profit_factor']:.2f}, avg {row['avg_return']:.2%}.")
    lines.extend(["", "## Best Clean Pre-2025", ""])
    lines.extend(ranked.to_markdown(index=False).splitlines())
    lines.extend(["", "## Start-Year 2021", ""])
    lines.extend(weak.to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
