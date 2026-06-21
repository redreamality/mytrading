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
import blend_keyk_tail_followthrough_addon_matrix as follow_addon
import blend_keyk_tail_followthrough_exit_matrix as follow_exit
import blend_keyk_tail_guard_matrix as tail_guard
import blend_keyk_tail_regime_filter_matrix as regime_filter
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "addboost_base_w0"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    tail_trades = follow_exit._selected_trades(args)
    prices = follow_exit._load_prices(Path(args.data_root), args.adjust, tail_trades)
    addons = follow_addon._trade_sets(tail_trades, prices, follow_exit._rules(args.addon_rules))
    boost_trades = _boost_trades(tail_trades, args)
    rows, curves = _run_matrix(base_curves, base_summary, tail_trades, addons, boost_trades, prices, args)
    _write_outputs(out_dir, rows, curves, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Combine score-bin tail, follow-through add-on, and regime boost sleeves.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_addon_boost_matrix")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--regime-rule", default="zz500_ret60_ge0")
    p.add_argument("--addon-rules", default="10:0.03")
    p.add_argument("--tail-weight", type=float, default=0.10)
    p.add_argument("--addon-weights", default="0,0.02,0.05,0.08")
    p.add_argument("--boost-weights", default="0,0.02,0.05,0.08")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _boost_trades(tail_trades: list[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    enriched = regime_filter._attach_regime(tail_trades, regime_filter._read_indexes(Path(args.data_root)))
    tokens = dict(regime_filter.RULES)[args.regime_rule]
    return [trade for trade in enriched if regime_filter._passes(trade, tokens)]


def _run_matrix(base_curves, base_summary, tail_trades, addon_sets, boost_trades, prices, args):
    rows: list[dict[str, Any]] = []
    curves: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        series = _base_series(base)
        rows.append(_row(BASE_VARIANT, window, start, end, series, base_summary[window], 0, 0, 0, args.tail_weight, 0.0, 0.0))
        curves.extend(blend_tail._curve_rows(BASE_VARIANT, window, _points(base), series))
    for addon_rule, addon_trades in sorted(addon_sets.items()):
        for addon_weight in blend_tail._weights(args.addon_weights):
            for boost_weight in blend_tail._weights(args.boost_weights):
                variant = _variant(addon_rule, args.regime_rule, args.tail_weight, addon_weight, boost_weight)
                for window, base in sorted(base_curves.items()):
                    start, end = base_summary[window]["start"], base_summary[window]["end"]
                    _, tail_series, tail_count = blend_tail._tail_curve(base, tail_trades, prices, start, end, args)
                    _, addon_series, addon_count = blend_tail._tail_curve(base, addon_trades, prices, start, end, args)
                    _, boost_series, boost_count = blend_tail._tail_curve(base, boost_trades, prices, start, end, args)
                    series = _blend_combo(base, tail_series, addon_series, boost_series, args.tail_weight, addon_weight, boost_weight)
                    rows.append(_row(variant, window, start, end, series, base_summary[window], tail_count, addon_count, boost_count, args.tail_weight, addon_weight, boost_weight))
                    curves.extend(blend_tail._curve_rows(variant, window, _points(base), series))
    return rows, curves


def _base_series(base_points) -> np.ndarray:
    return np.array([float(p["equity"]) for p in base_points if p["point"] != "start"], dtype=float)


def _points(base_points) -> list[dict[str, Any]]:
    return [{"date": p["date"], "point": p["point"]} for p in base_points if p["point"] != "start"]


def _blend_combo(base_points, tail_series, addon_series, boost_series, tail_weight: float, addon_weight: float, boost_weight: float) -> np.ndarray:
    base_weight = 1.0 - tail_weight - addon_weight - boost_weight
    return _base_series(base_points) * base_weight + tail_series * tail_weight + addon_series * addon_weight + boost_series * boost_weight


def _row(variant: str, window: str, start: str, end: str, series: np.ndarray, base, tail_count: int, addon_count: int, boost_count: int, tail_weight: float, addon_weight: float, boost_weight: float) -> dict[str, Any]:
    return {
        "variant": variant, "window": window, "start": start, "end": end,
        "tail_weight": tail_weight, "addon_weight": addon_weight, "boost_weight": boost_weight,
        "total_return": float(series[-1] - 1.0), "max_drawdown": blend_tail._max_drawdown(series),
        "sharpe_ratio": blend_tail._sharpe(series), "base_trades": base["trades"],
        "tail_trades": tail_count, "addon_trades": addon_count, "boost_trades": boost_count,
        "total_trades": int(base["trades"]) + tail_count + addon_count + boost_count,
    }


def _variant(addon_rule: str, regime_rule: str, tail_weight: float, addon_weight: float, boost_weight: float) -> str:
    return f"addboost_{addon_rule}_{regime_rule}_tail{int(tail_weight * 100)}_add{int(addon_weight * 100)}_boost{int(boost_weight * 100)}"


def _year_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({str(row["start"])[:4] for row in rows}):
        subset = [row for row in rows if str(row["start"]).startswith(year)]
        out.extend({"scope": f"start_year_{year}", **row} for row in feature_matrix._aggregate(subset))
    return out


def _write_outputs(out_dir: Path, rows, curves, args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = _year_summary(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "equity_curves.csv", curves)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_recommendation(out_dir / "recommendation.md", scoped, yearly)


def _write_recommendation(path: Path, scoped, yearly) -> None:
    df, yf = pd.DataFrame(scoped), pd.DataFrame(yearly)
    clean = df[df["scope"].eq("clean_pre_2025") & df["variant"].str.startswith("addboost_")]
    ranked = clean.sort_values(["window_profit_factor", "avg_return", "worst_drawdown"], ascending=[False, False, True])
    weak = yf[yf["scope"].eq("start_year_2021") & yf["variant"].str.startswith("addboost_")].sort_values("window_profit_factor", ascending=False)
    stress = df[df["scope"].eq("stress_2022_2023") & df["variant"].str.startswith("addboost_")]
    robust = _robust_rows(ranked, stress, weak)
    lines = ["# KeyK Tail Add-On + Regime Boost Matrix", "", "## Decision", ""]
    best = ranked.iloc[0]
    lines.append(f"- Best clean: `{best['variant']}` PF {best['window_profit_factor']:.2f}, payoff {best['payoff_ratio']:.2f}, avg {best['avg_return']:.2%}, DD {best['worst_drawdown']:.2%}.")
    if not robust.empty:
        row = robust.iloc[0]
        lines.append(f"- Best robust: `{row['variant']}` clean PF {row['window_profit_factor']:.2f}, avg {row['avg_return']:.2%}, DD {row['worst_drawdown']:.2%}.")
    if not weak.empty:
        row = weak.iloc[0]
        lines.append(f"- Best 2021 bucket: `{row['variant']}` PF {row['window_profit_factor']:.2f}, avg {row['avg_return']:.2%}.")
    lines.extend(["", "## Best Clean Pre-2025", ""])
    lines.extend(ranked.head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## Robust Candidates", ""])
    lines.extend(robust.head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## Start-Year 2021", ""])
    lines.extend(weak.head(12).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _robust_rows(clean: pd.DataFrame, stress: pd.DataFrame, weak: pd.DataFrame) -> pd.DataFrame:
    stress_map = stress.set_index("variant")["window_profit_factor"].to_dict()
    weak_map = weak.set_index("variant")["window_profit_factor"].to_dict()
    out = clean[clean["worst_drawdown"].le(0.05)].copy()
    out["stress_pf"] = out["variant"].map(stress_map)
    out["year2021_pf"] = out["variant"].map(weak_map)
    return out[out["stress_pf"].ge(3.0) & out["year2021_pf"].ge(1.0)].sort_values(["window_profit_factor", "avg_return"], ascending=False)


if __name__ == "__main__":
    raise SystemExit(main())
