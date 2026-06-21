from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blend_keyk_reclaim2_filtered_tail as blend_tail
import blend_keyk_tail_guard_matrix as tail_guard
import blend_keyk_tail_regime_filter_matrix as regime_filter
import blend_keyk_tail_score_bin_exit_matrix as scorebin
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "exitswitch_base_w0"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), args.base_variant)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), args.base_variant)
    if not base_curves or not base_summary:
        raise ValueError(f"missing base variant: {args.base_variant}")
    grouped = _grouped_scored_trades(args)
    trade_sets = _trade_sets(grouped, args)
    all_trades = [trade for trades in trade_sets.values() for trade in trades]
    prices = blend_tail._load_prices(Path(args.data_root), args.adjust, all_trades)
    rows = _run_matrix(base_curves, base_summary, trade_sets, prices, args)
    _write_outputs(out_dir, rows, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows), "variants": len(trade_sets)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Observable-regime exit switch probe for score-bin key_k tail.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--base-variant", default=blend_tail.BASE)
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_exit_regime_switch_probe")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--base-exit-rule", default="le24_time60_else_time120")
    p.add_argument("--override-exits", default="time120,tp50_stop8_time120,stop5_time120,stop5_time60,tp30_stop5_time120")
    p.add_argument("--regime-rules", default="zz500_ret60_ge0,hs300_ret60_ge0,cyb_ret60_ge0,zz500_above_ma60,hs300_above_ma60,zz500_ma60_and_ret60")
    p.add_argument("--tail-weights", default="0.05,0.10,0.15")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _grouped_scored_trades(args) -> dict[tuple[str, str], dict[str, dict[str, Any]]]:
    trades = scorebin._read_tail_trades(Path(args.tail_trades), scorebin.TAIL_VARIANTS)
    scored = scorebin._attach_scores(trades, Path(args.scores), args.score_lte)
    enriched = regime_filter._attach_regime(scored, regime_filter._read_indexes(Path(args.data_root)))
    return scorebin._group_by_event(enriched)


def _trade_sets(grouped, args) -> dict[str, list[dict[str, Any]]]:
    out = {f"ref_{args.base_exit_rule}": _selected(grouped, args.base_exit_rule, (), "")}
    rules = dict(regime_filter.RULES)
    for regime_name in _items(args.regime_rules):
        tokens = rules[regime_name]
        for override in _items(args.override_exits):
            key = f"{args.base_exit_rule}__{regime_name}__{override}"
            out[key] = _selected(grouped, args.base_exit_rule, tokens, override)
    return out


def _selected(grouped, base_rule: str, tokens: tuple[str, ...], override: str) -> list[dict[str, Any]]:
    rows = []
    for variants in grouped.values():
        score = float(next(iter(variants.values()))["score"])
        base_choice = scorebin._choose_variant(score, base_rule)
        if not base_choice or base_choice not in variants:
            continue
        base = variants[base_choice]
        if override and regime_filter._passes(base, tokens) and override in variants:
            rows.append(variants[override])
        else:
            rows.append(base)
    return rows


def _run_matrix(base_curves, base_summary, trade_sets, prices, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        series = [float(p["equity"]) for p in base if p["point"] != "start"]
        rows.append(blend_tail._row(BASE_VARIANT, window, start, end, pd.Series(series).to_numpy(), base_summary[window], 0, 0.0))
    for key, trades in sorted(trade_sets.items()):
        for weight in blend_tail._weights(args.tail_weights):
            variant = _variant(key, weight)
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                points, tail_series, tail_count = blend_tail._tail_curve(base, trades, prices, start, end, args)
                _, series = blend_tail._blend(base, points, tail_series, weight)
                rows.append(blend_tail._row(variant, window, start, end, series, base_summary[window], tail_count, weight))
    return rows


def _variant(key: str, weight: float) -> str:
    compact = key.replace("le24_time60_else_time120", "le24t60").replace("tp50_stop8_time120", "tp50s8")
    compact = compact.replace("tp30_stop5_time120", "tp30s5").replace("stop5_time120", "s5t120").replace("stop5_time60", "s5t60")
    return f"exitswitch_{compact}_w{int(weight * 100)}"


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = regime_filter._yearly_aggregates(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    (out_dir / "summary.json").write_text(json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_recommendation(out_dir / "recommendation.md", scoped, yearly)
    _write_audit(out_dir, scoped)


def _write_recommendation(path: Path, scoped: list[dict[str, Any]], yearly: list[dict[str, Any]]) -> None:
    df, yf = pd.DataFrame(scoped), pd.DataFrame(yearly)
    clean = df[df["scope"].eq("clean_pre_2025") & ~df["variant"].eq(BASE_VARIANT)].copy()
    ranked = clean.sort_values(["window_profit_factor", "avg_return", "worst_drawdown"], ascending=[False, False, True])
    lines = ["# KeyK Tail Exit Regime Switch Probe", "", "## Best Clean Pre-2025", ""]
    lines.extend(ranked.head(14).to_markdown(index=False).splitlines())
    for scope in ("all", "stress_2022_2023", "post_2024"):
        lines.extend(["", f"## {scope}", ""])
        focus = df[df["scope"].eq(scope) & ~df["variant"].eq(BASE_VARIANT)]
        lines.extend(focus.sort_values("window_profit_factor", ascending=False).head(10).to_markdown(index=False).splitlines())
    if not yf.empty:
        lines.extend(["", "## Start-Year 2021", ""])
        lines.extend(yf[yf["scope"].eq("start_year_2021")].sort_values("window_profit_factor", ascending=False).head(10).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_audit(out_dir: Path, scoped: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(scoped)
    rows = []
    scopes = ("all", "clean_pre_2025", "stress_2022_2023", "post_2024")
    variants = [v for v in sorted(df["variant"].unique()) if v != BASE_VARIANT and not v.startswith("exitswitch_ref_")]
    for variant in variants:
        weight = variant.rsplit("_w", 1)[1]
        ref = f"exitswitch_ref_le24t60_w{weight}"
        row = {"variant": variant, "reference_variant": ref, "tail_weight_pct": int(weight)}
        for scope in scopes:
            cur = _scope_row(df, scope, variant)
            base = _scope_row(df, scope, ref)
            row[f"{scope}_pf"] = float(cur["window_profit_factor"])
            row[f"{scope}_payoff"] = float(cur["payoff_ratio"])
            row[f"{scope}_avg_return"] = float(cur["avg_return"])
            row[f"{scope}_dd"] = float(cur["worst_drawdown"])
            row[f"{scope}_pf_delta_vs_ref"] = row[f"{scope}_pf"] - float(base["window_profit_factor"])
            row[f"{scope}_payoff_delta_vs_ref"] = row[f"{scope}_payoff"] - float(base["payoff_ratio"])
        if row["all_pf_delta_vs_ref"] > 0 and row["clean_pre_2025_pf_delta_vs_ref"] > 0 and row["stress_2022_2023_pf_delta_vs_ref"] > 0:
            decision = "candidate"
        elif row["post_2024_pf_delta_vs_ref"] > 0 and row["clean_pre_2025_pf_delta_vs_ref"] < 0:
            decision = "post_2024_only_diagnostic"
        else:
            decision = "reject_or_lower_priority"
        row["decision"] = decision
        rows.append(row)
    audit = pd.DataFrame(rows).sort_values(["all_pf_delta_vs_ref", "clean_pre_2025_pf_delta_vs_ref"], ascending=False)
    audit.to_csv(out_dir / "switch_audit.csv", index=False, encoding="utf-8-sig")
    focus = audit[[
        "variant", "decision", "all_pf", "clean_pre_2025_pf", "stress_2022_2023_pf", "post_2024_pf",
        "all_pf_delta_vs_ref", "clean_pre_2025_pf_delta_vs_ref", "stress_2022_2023_pf_delta_vs_ref",
        "post_2024_pf_delta_vs_ref", "all_payoff", "all_dd",
    ]]
    lines = ["# Exit Regime Switch Audit", "", "## Ranked By All PF Delta", ""]
    lines.extend(focus.head(20).to_markdown(index=False).splitlines())
    lines.extend(["", "## Candidates", ""])
    lines.extend(focus[focus["decision"].eq("candidate")].to_markdown(index=False).splitlines())
    (out_dir / "switch_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _scope_row(df: pd.DataFrame, scope: str, variant: str) -> pd.Series:
    rows = df[df["scope"].eq(scope) & df["variant"].eq(variant)]
    if rows.empty:
        raise ValueError(f"missing scope row: {scope} {variant}")
    return rows.iloc[0]


if __name__ == "__main__":
    raise SystemExit(main())
