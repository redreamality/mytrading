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
import blend_keyk_reclaim2_filtered_tail as blend_tail
import blend_keyk_tail_addon_boost_matrix as addboost
import blend_keyk_tail_followthrough_addon_matrix as follow_addon
import blend_keyk_tail_followthrough_exit_matrix as follow_exit
import run_keyk_big_bullish_feature_matrix as feature_matrix

def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = _variant_spec(args.variant)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    tail_trades = follow_exit._selected_trades(args)
    prices = follow_exit._load_prices(Path(args.data_root), args.adjust, tail_trades)
    addons = follow_addon._trade_sets(tail_trades, prices, [(spec["addon_rule"], spec["observe_days"], spec["min_gain"])])
    boost_trades = addboost._boost_trades(tail_trades, args)
    losses = _loss_rows(Path(args.matrix_summary), args.variant, args.max_windows)
    window_rows, trade_rows = _audit_losses(losses, base_curves, base_summary, tail_trades, addons[spec["addon_rule"]], boost_trades, prices, spec, args)
    code_rows = _code_summary(trade_rows)
    feature_matrix._write_csv(out_dir / "loss_window_components.csv", window_rows)
    feature_matrix._write_csv(out_dir / "loss_window_trades.csv", trade_rows)
    feature_matrix._write_csv(out_dir / "code_loss_summary.csv", code_rows)
    _write_summary(out_dir, args, window_rows, code_rows)
    print(json.dumps({"out_dir": str(out_dir), "loss_windows": len(window_rows), "trade_rows": len(trade_rows)}, ensure_ascii=False, indent=2))
    return 0

def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Audit loss windows for KeyK add-on + regime boost candidates.")
    p.add_argument("--matrix-summary", default="artifacts/backtest/keyk_tail_addon_boost_matrix/summary.csv")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_addon_boost_loss_audit")
    p.add_argument("--variant", default="addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost5")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--regime-rule", default="zz500_ret60_ge0")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    p.add_argument("--max-windows", type=int, default=0)
    return p.parse_args()

def _variant_spec(variant: str) -> dict[str, Any]:
    match = re.match(r"(?:addboost|cashbase)_d(\d+)_g(\d+)_(.+)_tail(\d+)_add(\d+)_boost(\d+)(?:_base(\d+))?$", variant)
    if not match:
        raise ValueError(f"unsupported variant: {variant}")
    tail = int(match.group(4)) / 100.0
    addon = int(match.group(5)) / 100.0
    boost = int(match.group(6)) / 100.0
    base = int(match.group(7)) / 100.0 if match.group(7) else 1.0 - tail - addon - boost
    return {
        "addon_rule": f"d{match.group(1)}_g{match.group(2)}",
        "observe_days": int(match.group(1)),
        "min_gain": int(match.group(2)) / 100.0,
        "regime_rule": match.group(3),
        "tail_weight": tail,
        "addon_weight": addon,
        "boost_weight": boost,
        "base_weight": base,
        "cash_weight": max(0.0, 1.0 - base - tail - addon - boost),
    }

def _loss_rows(path: Path, variant: str, limit: int) -> list[dict[str, Any]]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    rows = df[df["variant"].eq(variant) & df["total_return"].lt(0)].sort_values("total_return")
    if limit > 0:
        rows = rows.head(limit)
    return rows.to_dict(orient="records")

def _audit_losses(losses, base_curves, base_summary, tail_trades, addon_trades, boost_trades, prices, spec, args):
    window_rows, trade_rows = [], []
    for row in losses:
        window, start, end = row["window"], row["start"], row["end"]
        base = base_curves[window]
        series = {"base": addboost._base_series(base)}
        accepted: dict[str, list[dict[str, Any]]] = {}
        for sleeve, trades in (("tail", tail_trades), ("addon", addon_trades), ("boost", boost_trades)):
            accepted[sleeve] = _accepted(trades, start, end, args.max_positions)
            _, series[sleeve], _ = blend_tail._tail_curve(base, trades, prices, start, end, args)
        component = _component_row(row, series, spec)
        window_rows.append(component)
        for sleeve, trades in accepted.items():
            trade_rows.extend(_trade_rows(window, start, end, sleeve, trades, spec))
    return window_rows, trade_rows

def _accepted(trades: list[dict[str, Any]], start: str, end: str, max_positions: int) -> list[dict[str, Any]]:
    start_day, end_day = pd.Timestamp(start).date(), pd.Timestamp(end).date()
    candidates = sorted([t for t in trades if start_day <= pd.Timestamp(t["buy_date"]).date() <= end_day], key=lambda t: (t["buy_date"], t["code"]))
    return blend_tail._accepted_trades(candidates, max_positions)

def _component_row(row, series: dict[str, np.ndarray], spec: dict[str, Any]) -> dict[str, Any]:
    weights = {
        "base": spec.get("base_weight", 1.0 - spec["tail_weight"] - spec["addon_weight"] - spec["boost_weight"]),
        "tail": spec["tail_weight"],
        "addon": spec["addon_weight"],
        "boost": spec["boost_weight"],
    }
    out = {k: row[k] for k in ("variant", "window", "start", "end", "total_return", "max_drawdown")}
    out["base_weight"] = weights["base"]
    out["cash_weight"] = spec.get("cash_weight", 0.0)
    for sleeve, values in series.items():
        ret = float(values[-1] - 1.0)
        out[f"{sleeve}_return"] = ret
        out[f"{sleeve}_weighted_contribution"] = ret * weights[sleeve]
    sleeves = ("base", "tail", "addon", "boost")
    out["worst_sleeve"] = min(sleeves, key=lambda item: out[f"{item}_weighted_contribution"])
    out["positive_sleeves"] = sum(out[f"{item}_weighted_contribution"] > 0 for item in sleeves)
    return out


def _trade_rows(window: str, start: str, end: str, sleeve: str, trades: list[dict[str, Any]], spec: dict[str, Any]) -> list[dict[str, Any]]:
    weight = {"tail": spec["tail_weight"], "addon": spec["addon_weight"], "boost": spec["boost_weight"]}[sleeve]
    rows = []
    for trade in trades:
        ret = float(trade["return"])
        rows.append({
            "window": window, "start": start, "end": end, "sleeve": sleeve,
            "code": trade["code"], "buy_signal_date": trade.get("buy_signal_date", ""),
            "buy_date": trade["buy_date"], "sell_date": trade["sell_date"],
            "return": ret, "weighted_return": ret * weight,
            "score": trade.get("score", ""), "trigger_date": trade.get("trigger_date", ""),
            "source_buy_date": trade.get("source_buy_date", ""),
        })
    return rows


def _code_summary(trade_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not trade_rows:
        return []
    df = pd.DataFrame(trade_rows)
    rows = []
    for code, subset in df.groupby("code"):
        returns = subset["weighted_return"].astype(float)
        rows.append({
            "code": code, "rows": int(len(subset)), "windows": int(subset["window"].nunique()),
            "sleeves": ",".join(sorted(set(subset["sleeve"]))),
            "sum_weighted_return": float(returns.sum()),
            "min_trade_return": float(subset["return"].astype(float).min()),
            "negative_rows": int((subset["return"].astype(float) < 0).sum()),
        })
    return sorted(rows, key=lambda item: item["sum_weighted_return"])


def _write_summary(out_dir: Path, args, window_rows, code_rows) -> None:
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "loss_windows": len(window_rows), "top_codes": code_rows[:10]}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# KeyK AddBoost Loss Window Audit", "", "## Diagnosis", ""]
    lines.extend(_diagnosis_lines(window_rows, out_dir / "loss_window_trades.csv"))
    lines.extend(["", "## Loss Windows", ""])
    lines.extend(pd.DataFrame(window_rows).to_markdown(index=False).splitlines())
    lines.extend(["", "## Repeated Codes", ""])
    lines.extend(pd.DataFrame(code_rows[:20]).to_markdown(index=False).splitlines())
    lines.extend(["", "## Files", "", "- loss_window_components.csv", "- loss_window_trades.csv", "- code_loss_summary.csv"])
    (out_dir / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _diagnosis_lines(window_rows: list[dict[str, Any]], trade_path: Path) -> list[str]:
    if not window_rows:
        return ["- No loss windows for this variant."]
    frame = pd.DataFrame(window_rows)
    counts = frame["worst_sleeve"].value_counts().to_dict()
    total = len(frame)
    worst = frame.sort_values("total_return").iloc[0]
    lines = [
        f"- Loss windows: {total}; worst window `{worst['window']}` return {float(worst['total_return']):.2%}.",
        "- Worst sleeve counts: " + ", ".join(f"{k}={v}" for k, v in counts.items()) + ".",
    ]
    if trade_path.exists():
        trades = pd.read_csv(trade_path, encoding="utf-8-sig")
        neg = trades[trades["return"].astype(float).lt(0)]
        by_sleeve = neg["sleeve"].value_counts().to_dict()
        lines.append("- Negative accepted trade rows: " + ", ".join(f"{k}={v}" for k, v in by_sleeve.items()) + ".")
    if counts.get("base", 0) / total >= 0.5:
        lines.append("- Most loss windows are base-sleeve dominated; addboost-specific filtering is not the first fix.")
    else:
        lines.append("- Loss windows are tail/addon/boost dominated; inspect generic entry filters before increasing weights.")
    return lines


if __name__ == "__main__":
    raise SystemExit(main())
