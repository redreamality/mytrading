from __future__ import annotations

import argparse
import json
import re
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
import blend_keyk_tail_quality_boost_base_cash_matrix as qboost
import blend_keyk_tail_regime_filter_matrix as regime_filter
import keyk_tail_amount_guard_rules as amount_guard
import run_keyk_big_bullish_feature_matrix as feature_matrix


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = loss_audit._variant_spec(args.base_variant)
    qspec = _qboost_spec(args.variant)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    trades, addons, boost_trades, quality, prices = _trade_sets(spec, qspec, args)
    losses = loss_audit._loss_rows(Path(args.matrix_summary), args.variant, args.max_windows)
    window_rows, trade_rows = _audit_losses(losses, base_curves, base_summary, trades, addons, boost_trades, quality, prices, spec, qspec, args)
    code_rows = loss_audit._code_summary(trade_rows)
    feature_matrix._write_csv(out_dir / "loss_window_components.csv", window_rows)
    feature_matrix._write_csv(out_dir / "loss_window_trades.csv", trade_rows)
    feature_matrix._write_csv(out_dir / "code_loss_summary.csv", code_rows)
    _write_summary(out_dir, args, window_rows, code_rows)
    print(json.dumps({"out_dir": str(out_dir), "loss_windows": len(window_rows), "trade_rows": len(trade_rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Audit loss windows for KeyK quality-boost candidates.")
    p.add_argument("--matrix-summary", default="artifacts/backtest/keyk_tail_quality_boost_weight_sensitivity/summary.csv")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_quality_boost_loss_audit")
    p.add_argument("--variant", default="qboost_raw_gte2_addon_q2_base25")
    p.add_argument("--base-variant", default="addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost5")
    p.add_argument("--guard-rule", default="amount_lte33_if_zz500_ret60_ge5")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--regime-rule", default="zz500_ret60_ge0")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    p.add_argument("--max-windows", type=int, default=0)
    return p.parse_args()


def _qboost_spec(variant: str) -> dict[str, Any]:
    match = re.match(r"qboost_(.+)_(tail|addon|both)_q(\d+)_base(\d+)$", variant)
    if not match:
        raise ValueError(f"unsupported qboost variant: {variant}")
    return {
        "quality_rule": match.group(1),
        "quality_source": match.group(2),
        "quality_weight": int(match.group(3)) / 100.0,
        "base_weight": int(match.group(4)) / 100.0,
    }


def _trade_sets(spec: dict[str, Any], qspec: dict[str, Any], args):
    scored = tail_guard._enrich_trades(follow_exit._selected_trades(args), Path(args.scores), Path(args.data_root), args.adjust)
    tail_trades = regime_filter._attach_regime(scored, regime_filter._read_indexes(Path(args.data_root)))
    rules = dict(base_cash._guard_specs(args.guard_rule))[args.guard_rule]
    filtered = [trade for trade in tail_trades if amount_guard.passes(trade, args.guard_rule, rules)]
    prices = follow_exit._load_prices(Path(args.data_root), args.adjust, filtered)
    addons = follow_addon._trade_sets(filtered, prices, [(spec["addon_rule"], spec["observe_days"], spec["min_gain"])])[spec["addon_rule"]]
    boost_trades = addboost._boost_trades(filtered, args)
    quality = qboost._quality_trades(qspec["quality_source"], filtered, addons, qboost.QUALITY_RULES[qspec["quality_rule"]])
    return filtered, addons, boost_trades, quality, prices


def _audit_losses(losses, base_curves, base_summary, tail_trades, addons, boost_trades, quality, prices, spec, qspec, args):
    window_rows, trade_rows = [], []
    for row in losses:
        window, start, end = row["window"], row["start"], row["end"]
        base = base_curves[window]
        series: dict[str, np.ndarray] = {"base": addboost._base_series(base)}
        accepted: dict[str, list[dict[str, Any]]] = {}
        for sleeve, trades in (("tail", tail_trades), ("addon", addons), ("boost", boost_trades), ("quality", quality)):
            accepted[sleeve] = loss_audit._accepted(trades, start, end, args.max_positions)
            _, series[sleeve], _ = blend_tail._tail_curve(base, trades, prices, start, end, args)
        window_rows.append(_component_row(row, series, spec, qspec))
        for sleeve, trades in accepted.items():
            trade_rows.extend(_trade_rows(window, start, end, sleeve, trades, spec, qspec))
    return window_rows, trade_rows


def _component_row(row, series: dict[str, np.ndarray], spec: dict[str, Any], qspec: dict[str, Any]) -> dict[str, Any]:
    weights = {
        "base": qspec["base_weight"],
        "tail": spec["tail_weight"],
        "addon": spec["addon_weight"],
        "boost": spec["boost_weight"],
        "quality": qspec["quality_weight"],
    }
    out = {k: row[k] for k in ("variant", "window", "start", "end", "total_return", "max_drawdown")}
    out["cash_weight"] = 1.0 - sum(weights.values())
    for sleeve, values in series.items():
        ret = float(values[-1] - 1.0)
        out[f"{sleeve}_return"] = ret
        out[f"{sleeve}_weighted_contribution"] = ret * weights[sleeve]
    out["worst_sleeve"] = min(weights, key=lambda item: out[f"{item}_weighted_contribution"])
    out["positive_sleeves"] = sum(out[f"{item}_weighted_contribution"] > 0 for item in weights)
    return out


def _trade_rows(window: str, start: str, end: str, sleeve: str, trades: list[dict[str, Any]], spec: dict[str, Any], qspec: dict[str, Any]) -> list[dict[str, Any]]:
    weights = {"tail": spec["tail_weight"], "addon": spec["addon_weight"], "boost": spec["boost_weight"], "quality": qspec["quality_weight"]}
    rows = []
    for trade in trades:
        ret = float(trade["return"])
        rows.append({
            "window": window, "start": start, "end": end, "sleeve": sleeve,
            "code": trade["code"], "buy_signal_date": trade.get("buy_signal_date", ""),
            "buy_date": trade["buy_date"], "sell_date": trade["sell_date"],
            "return": ret, "weighted_return": ret * weights[sleeve],
            "score": trade.get("score", ""), "raw_count": trade.get("raw_count", ""),
            "source_buy_date": trade.get("source_buy_date", ""),
        })
    return rows


def _write_summary(out_dir: Path, args, window_rows, code_rows) -> None:
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "loss_windows": len(window_rows), "top_codes": code_rows[:10]}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    frame = pd.DataFrame(window_rows)
    counts = frame["worst_sleeve"].value_counts().to_dict() if not frame.empty else {}
    lines = ["# KeyK Quality Boost Loss Window Audit", "", "## Diagnosis", ""]
    if frame.empty:
        lines.append("- No loss windows for this variant.")
    else:
        worst = frame.sort_values("total_return").iloc[0]
        lines.append(f"- Loss windows: {len(frame)}; worst window `{worst['window']}` return {float(worst['total_return']):.2%}.")
        lines.append("- Worst sleeve counts: " + ", ".join(f"{k}={v}" for k, v in counts.items()) + ".")
        if counts.get("base", 0) / len(frame) >= 0.5:
            lines.append("- Most loss windows are base-sleeve dominated; quality boost should remain sizing-only.")
    lines.extend(["", "## Loss Windows", ""])
    lines.extend(frame.to_markdown(index=False).splitlines())
    lines.extend(["", "## Repeated Codes", ""])
    lines.extend(pd.DataFrame(code_rows[:20]).to_markdown(index=False).splitlines())
    lines.extend(["", "## Files", "", "- loss_window_components.csv", "- loss_window_trades.csv", "- code_loss_summary.csv"])
    (out_dir / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
