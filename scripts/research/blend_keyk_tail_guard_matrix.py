from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blend_keyk_reclaim2_filtered_tail as blend_tail
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "tailguard_base_w0"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    trades = blend_tail._read_tail_trades(Path(args.tail_trades), blend_tail.TAIL)
    enriched = _enrich_trades(trades, Path(args.scores), Path(args.data_root), args.adjust)
    prices = blend_tail._load_prices(Path(args.data_root), args.adjust, enriched)
    rows, curves = _run_matrix(base_curves, base_summary, enriched, prices, args)
    _write_outputs(out_dir, rows, curves, enriched, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Blend reclaim2+big with guarded filtered-signal tail sleeve.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_guard_matrix")
    p.add_argument("--tail-weights", default="0.05,0.10,0.15")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _enrich_trades(trades: list[dict[str, Any]], score_path: Path, data_root: Path, adjust: str) -> list[dict[str, Any]]:
    score_map = _read_scores(score_path)
    out = []
    for trade in trades:
        row = dict(trade)
        row.update(score_map.get((row["code"], row["buy_signal_date"]), {}))
        row.update(_signal_features(row, data_root, adjust))
        out.append(row)
    return out


def _read_scores(path: Path) -> dict[tuple[str, str], dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {
            (r["code"], r["date"]): {"score": float(r["score"]), "raw_count": int(float(r["raw_count"]))}
            for r in csv.DictReader(f)
        }


def _signal_features(trade: dict[str, Any], data_root: Path, adjust: str) -> dict[str, float]:
    df = pd.read_csv(data_root / "kline" / "cn-equity" / "day" / adjust / f"{trade['code']}.csv", encoding="utf-8-sig")
    df["date"] = pd.to_datetime(df["date"]).dt.date
    day = pd.Timestamp(trade["buy_signal_date"]).date()
    matches = np.flatnonzero(df["date"].to_numpy() == day)
    if len(matches) == 0:
        return {}
    idx = int(matches[0])
    cur = df.iloc[idx]
    prev = df.iloc[idx - 1] if idx > 0 else cur
    vol20 = float(df.iloc[max(0, idx - 20):idx]["volume"].mean())
    ma20 = float(df.iloc[:idx + 1]["close"].tail(20).mean())
    ma60 = float(df.iloc[:idx + 1]["close"].tail(60).mean())
    return {
        "pct_chg": float(cur["close"] / prev["close"] - 1.0) if idx > 0 else 0.0,
        "range_pct": float(cur["high"] / cur["low"] - 1.0),
        "volume_ratio20": float(cur["volume"] / vol20) if vol20 else 0.0,
        "turnover_rate": float(cur.get("turnover_rate", 0.0)),
        "amount_billion": float(cur.get("amount", 0.0)) / 1e8,
        "ret20": float(cur["close"] / df.iloc[max(0, idx - 20)]["close"] - 1.0),
        "close_ma60_ratio": float(cur["close"] / ma60 - 1.0) if ma60 else 0.0,
    }


def _run_matrix(base_curves, base_summary, trades, prices, args) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows, curves = [], []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        series = np.array([float(p["equity"]) for p in base if p["point"] != "start"], dtype=float)
        rows.append(blend_tail._row(BASE_VARIANT, window, start, end, series, base_summary[window], 0, 0.0))
        curves.extend(blend_tail._curve_rows(BASE_VARIANT, window, [p for p in base if p["point"] != "start"], series))
    for spec in _filter_specs():
        filtered = [t for t in trades if _passes(t, spec[1])]
        for weight in blend_tail._weights(args.tail_weights):
            variant = f"tailguard_{spec[0]}_w{int(weight * 100)}"
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                tail_points, tail_series, tail_count = blend_tail._tail_curve(base, filtered, prices, start, end, args)
                points, series = blend_tail._blend(base, tail_points, tail_series, weight)
                rows.append(blend_tail._row(variant, window, start, end, series, base_summary[window], tail_count, weight))
                curves.extend(blend_tail._curve_rows(variant, window, points, series))
    return rows, curves


def _filter_specs() -> list[tuple[str, dict[str, tuple[str, float]]]]:
    return [
        ("all", {}),
        ("score_lte28", {"score": ("<=", 28.0)}),
        ("raw_gte2", {"raw_count": (">=", 2.0)}),
        ("vol_lte34", {"volume_ratio20": ("<=", 3.4)}),
        ("turn_lte4", {"turnover_rate": ("<=", 4.0)}),
        ("amount_lte33", {"amount_billion": ("<=", 3.3)}),
        ("ret20_lte10", {"ret20": ("<=", 0.10)}),
        ("calm_combo", {"volume_ratio20": ("<=", 3.4), "turnover_rate": ("<=", 4.0)}),
        ("low_heat", {"pct_chg": ("<=", 0.075), "range_pct": ("<=", 0.106), "volume_ratio20": ("<=", 4.05)}),
    ]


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


def _scoped_aggregates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    scopes = {
        "all": rows,
        "clean_pre_2025": [r for r in rows if r["end"] < "2025-01-01"],
        "stress_2022_2023": [r for r in rows if "2022-01-01" <= r["start"] <= "2023-12-31"],
        "post_2024": [r for r in rows if r["start"] >= "2025-01-01"],
    }
    out = []
    for scope, subset in scopes.items():
        if subset:
            out.extend({"scope": scope, **row} for row in feature_matrix._aggregate(subset))
    return out


def _worst_rows(rows: list[dict[str, Any]], count: int = 5) -> list[dict[str, Any]]:
    out = []
    for variant in sorted({r["variant"] for r in rows}):
        out.extend({k: r[k] for k in ("variant", "window", "start", "end", "total_return", "max_drawdown")}
                   for r in sorted([x for x in rows if x["variant"] == variant], key=lambda x: x["total_return"])[:count])
    return out


def _write_outputs(out_dir: Path, rows, curves, trades, args) -> None:
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "equity_curves.csv", curves)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", _scoped_aggregates(rows))
    feature_matrix._write_csv(out_dir / "worst_windows.csv", _worst_rows(rows))
    feature_matrix._write_csv(out_dir / "tail_trade_features.csv", _feature_export(trades))
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _feature_export(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    keys = ["code", "buy_signal_date", "return", "score", "raw_count", "volume_ratio20", "turnover_rate", "amount_billion", "ret20"]
    return [{k: row.get(k, "") for k in keys} for row in trades]


if __name__ == "__main__":
    raise SystemExit(main())
