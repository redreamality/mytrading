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
import blend_keyk_tail_regime_filter_matrix as regime_filter
import blend_keyk_tail_score_bin_exit_matrix as scorebin


EXIT_VARIANTS = (
    "time30", "time60", "time120", "stop5_time60", "stop5_time120",
    "tp20_stop5_time60", "tp30_stop5_time120", "tp50_stop8_time120",
    "trail20dd10_stop5_time120", "trail30dd12_stop5_time120",
)
TAIL_THRESHOLDS = (0.30, 0.50)

def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    grouped = _scored_trade_groups(args)
    selected = _selected_events(grouped, args.scorebin_rule)
    enriched = regime_filter._attach_regime(selected, regime_filter._read_indexes(Path(args.data_root)))
    pools = _pools(enriched, args.regime_rule)
    forward = _forward_map(Path(args.forward_detail))
    detail = _detail_rows(pools, grouped, forward)
    payoff = _payoff_summary(detail)
    capture = _capture_summary(detail)
    _write_csv(out_dir / "event_exit_detail.csv", detail)
    _write_csv(out_dir / "exit_payoff_summary.csv", payoff)
    _write_csv(out_dir / "tail_capture_summary.csv", capture)
    _write_summary(out_dir, args, pools, payoff, capture)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(detail)}, ensure_ascii=False, indent=2))
    return 0

def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Payoff/capture diagnostics for latest KeyK tail exits.")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--forward-detail", default="artifacts/research/keyk_tail_scorebin_forward_gain_stats/event_gain_detail.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--output", default="artifacts/research/keyk_tail_exit_payoff_capture")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--regime-rule", default="zz500_ret60_ge0")
    return p.parse_args()

def _scored_trade_groups(args: argparse.Namespace) -> dict[tuple[str, str], dict[str, dict[str, Any]]]:
    score_map = _score_map(Path(args.scores))
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    wanted = set(EXIT_VARIANTS) | set(scorebin.TAIL_VARIANTS)
    with Path(args.tail_trades).open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["variant"] not in wanted:
                continue
            score = score_map.get((row["code"], row["buy_signal_date"]))
            if score is None or score > args.score_lte:
                continue
            item = {**row, "score": score, "return": float(row["return"]), "holding_days": int(float(row["holding_days"]))}
            grouped.setdefault((row["code"], row["buy_signal_date"]), {})[row["variant"]] = item
    return grouped

def _score_map(path: Path) -> dict[tuple[str, str], float]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {(r["code"], r["date"]): float(r["score"]) for r in csv.DictReader(f)}

def _selected_events(grouped: dict[tuple[str, str], dict[str, dict[str, Any]]], rule: str) -> list[dict[str, Any]]:
    rows = []
    for variants in grouped.values():
        choice = scorebin._choose_variant(float(next(iter(variants.values()))["score"]), rule)
        if choice and choice in variants:
            rows.append({**variants[choice], "selected_exit_variant": choice})
    return rows

def _pools(rows: list[dict[str, Any]], regime_rule: str) -> dict[str, list[dict[str, Any]]]:
    tokens = dict(regime_filter.RULES)[regime_rule]
    passed = [r for r in rows if regime_filter._passes(r, tokens)]
    failed = [r for r in rows if not regime_filter._passes(r, tokens)]
    return {"latest_scorebin_all": rows, f"latest_scorebin_{regime_rule}": passed, f"latest_scorebin_not_{regime_rule}": failed}

def _forward_map(path: Path) -> dict[tuple[str, str], dict[str, float]]:
    out = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["variant"] != "latest_scorebin_all":
                continue
            try:
                max60, max120, days120 = float(row["max_gain_60d"]), float(row["max_gain_120d"]), float(row["days_to_max_120d"])
            except (KeyError, TypeError, ValueError):
                continue
            out[(row["code"], row["signal_date"])] = {
                "max_gain_60d": max60,
                "max_gain_120d": max120,
                "days_to_max_120d": days120,
            }
    return out

def _detail_rows(pools, grouped, forward: dict[tuple[str, str], dict[str, float]]) -> pd.DataFrame:
    rows = []
    for pool, events in pools.items():
        for event in events:
            key = (event["code"], event["buy_signal_date"])
            fw = forward.get(key)
            if not fw:
                continue
            rows.extend(_event_exit_rows(pool, event, grouped[key], fw))
    return pd.DataFrame(rows)

def _event_exit_rows(pool: str, event: dict[str, Any], variants: dict[str, dict[str, Any]], fw: dict[str, float]) -> list[dict[str, Any]]:
    rows = []
    labels = list(EXIT_VARIANTS) + ["scorebin_selected"]
    for label in labels:
        trade = variants.get(event["selected_exit_variant"]) if label == "scorebin_selected" else variants.get(label)
        if not trade:
            continue
        ret = float(trade["return"])
        max120 = float(fw["max_gain_120d"])
        rows.append({
            "pool": pool, "exit_variant": label, "code": event["code"], "signal_date": event["buy_signal_date"],
            "score": float(event["score"]), "realized_return": ret, "holding_days": int(trade["holding_days"]),
            "max_gain_60d": float(fw["max_gain_60d"]), "max_gain_120d": max120,
            "days_to_max_120d": float(fw["days_to_max_120d"]),
            "capture_120d": ret / max120 if max120 > 0 else np.nan,
        })
    return rows

def _payoff_summary(detail: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (pool, variant), sub in detail.groupby(["pool", "exit_variant"], sort=False):
        gains = sub["realized_return"].astype(float)
        wins, losses = gains[gains > 0], gains[gains < 0]
        rows.append({
            "pool": pool, "exit_variant": variant, "n": int(len(gains)), "win_rate": _rate(gains > 0),
            "avg_return": _mean(gains), "median_return": _median(gains), "p10_return": _quantile(gains, 0.1),
            "p90_return": _quantile(gains, 0.9), "max_win": _max(gains), "max_loss": _min(gains),
            "profit_factor": round(float(wins.sum() / abs(losses.sum())), 6) if len(losses) and abs(losses.sum()) > 0 else np.inf,
            "payoff_ratio": round(float(wins.mean() / abs(losses.mean())), 6) if len(wins) and len(losses) else np.inf,
            "avg_holding_days": _mean(sub["holding_days"].astype(float)),
        })
    return pd.DataFrame(rows)

def _capture_summary(detail: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (pool, variant), sub in detail.groupby(["pool", "exit_variant"], sort=False):
        for threshold in TAIL_THRESHOLDS:
            tail = sub[sub["max_gain_120d"].astype(float) >= threshold]
            cap = tail["capture_120d"].astype(float).replace([np.inf, -np.inf], np.nan).dropna()
            rows.append({
                "pool": pool, "exit_variant": variant, "tail_threshold": threshold, "tail_events": int(len(tail)),
                "positive_realized_rate": _rate(tail["realized_return"].astype(float) > 0),
                "median_capture_120d": _median(cap), "avg_capture_120d": _mean(cap),
                "missed_tail_rate": _rate(tail["realized_return"].astype(float) < threshold / 2),
                "loss_after_tail_rate": _rate(tail["realized_return"].astype(float) <= 0),
        })
    return pd.DataFrame(rows)

def _write_csv(path: Path, df: pd.DataFrame) -> None:
    df.to_csv(path, index=False, encoding="utf-8-sig")

def _write_summary(out_dir: Path, args: argparse.Namespace, pools, payoff: pd.DataFrame, capture: pd.DataFrame) -> None:
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "pool_events": {k: len(v) for k, v in pools.items()}}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    focus = payoff[payoff["pool"].eq(f"latest_scorebin_{args.regime_rule}")].sort_values(["profit_factor", "payoff_ratio"], ascending=False)
    cap = capture[(capture["pool"].eq(f"latest_scorebin_{args.regime_rule}")) & (capture["tail_threshold"].eq(0.5))]
    lines = ["# KeyK Tail Exit Payoff Capture", "", "## Boost Pool Payoff", ""]
    lines.extend(focus.to_markdown(index=False).splitlines())
    lines.extend(["", "## Boost Pool 50% Tail Capture", ""])
    lines.extend(cap.to_markdown(index=False).splitlines())
    (out_dir / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

def _rate(mask: pd.Series) -> float:
    return round(float(mask.mean()), 6) if len(mask) else np.nan

def _mean(series: pd.Series) -> float:
    return round(float(series.mean()), 6) if len(series) else np.nan

def _median(series: pd.Series) -> float:
    return round(float(series.median()), 6) if len(series) else np.nan

def _quantile(series: pd.Series, q: float) -> float:
    return round(float(series.quantile(q)), 6) if len(series) else np.nan

def _max(series: pd.Series) -> float:
    return round(float(series.max()), 6) if len(series) else np.nan

def _min(series: pd.Series) -> float:
    return round(float(series.min()), 6) if len(series) else np.nan

if __name__ == "__main__":
    raise SystemExit(main())
