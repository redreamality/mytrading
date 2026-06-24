from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_keyk_big_bullish_feature_matrix as feature_matrix


SIGNAL = "key_entry_signal_stop5__big_no_stop"
RECLAIM2 = "key_entry_reclaim2_stop5__big_no_stop"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    curves = _read_curves(Path(args.curves))
    summary = _read_summary(Path(args.summary))
    legs = _read_legs(Path(args.legs))
    rows: list[dict[str, Any]] = []
    curve_rows: list[dict[str, Any]] = []
    for weight in _weights(args.reclaim_weights):
        variant = f"key_entry_blend_reclaim{int(weight * 100)}_stop5__big_no_stop"
        for window in _windows(curves, SIGNAL):
            points, series = _blend_curve(curves[(SIGNAL, window)], curves[(RECLAIM2, window)], weight)
            rows.append(_row(variant, window, series, weight, summary, legs))
            curve_rows.extend(_curve_rows(variant, window, points, series))
    _write_outputs(out_dir, rows, curve_rows, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Blend key_k signal and reclaim2 entry confirmation curves.")
    p.add_argument("--curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--legs", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/legs.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_entry_confirmation_blend")
    p.add_argument("--reclaim-weights", default="0,0.25,0.5,0.75,1")
    return p.parse_args()


def _read_curves(path: Path) -> dict[tuple[str, str], list[dict[str, Any]]]:
    out: dict[tuple[str, str], list[dict[str, Any]]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            out.setdefault((row["variant"], row["window"]), []).append({
                "date": row["date"], "point": row["point"], "equity": float(row["equity_norm"]),
            })
    return out


def _read_summary(path: Path) -> dict[tuple[str, str], int]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {(row["variant"], row["window"]): int(row["total_trades"]) for row in csv.DictReader(f)}


def _read_legs(path: Path) -> dict[tuple[str, str], int]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {(row["variant"], row["window"]): int(row["total_trades"]) for row in csv.DictReader(f)}


def _windows(curves: dict[tuple[str, str], list[dict[str, Any]]], variant: str) -> list[str]:
    return sorted(window for name, window in curves if name == variant)


def _weights(raw: str) -> list[float]:
    return [float(item.strip()) for item in raw.split(",") if item.strip()]


def _blend_curve(signal_curve, reclaim_curve, reclaim_weight: float) -> tuple[list[dict[str, str]], np.ndarray]:
    points = _merged_points(signal_curve, reclaim_curve)
    keys = [(point["date"], point["point"]) for point in points]
    signal = _align(signal_curve, keys)
    reclaim = _align(reclaim_curve, keys)
    return points, signal * (1.0 - reclaim_weight) + reclaim * reclaim_weight


def _merged_points(*curves) -> list[dict[str, str]]:
    by_key = {}
    for curve in curves:
        for point in curve:
            by_key[(point["date"], point["point"])] = {"date": point["date"], "point": point["point"]}
    return [by_key[key] for key in sorted(by_key, key=lambda k: (k[0], 0 if k[1] == "start" else 1, k[1]))]


def _align(curve, keys) -> np.ndarray:
    values = {(point["date"], point["point"]): float(point["equity"]) for point in curve}
    current = 1.0
    out = []
    for key in keys:
        current = values.get(key, current)
        out.append(current)
    return np.array(out, dtype=float)


def _row(variant: str, window: str, series: np.ndarray, reclaim_weight: float, summary, legs) -> dict[str, Any]:
    trades = _trade_count(window, reclaim_weight, summary, legs)
    return {
        "variant": variant, "window": window, "reclaim_weight": reclaim_weight,
        "signal_weight": 1.0 - reclaim_weight,
        "total_return": float(series[-1] - 1.0),
        "max_drawdown": _max_drawdown(series),
        "sharpe_ratio": _sharpe(series),
        "signal_trades": legs[("key_entry_signal", window)],
        "reclaim2_trades": legs[("key_entry_reclaim2", window)],
        "big_trades": legs[("big_no_stop", window)],
        "total_trades": trades,
    }


def _trade_count(window: str, reclaim_weight: float, summary, legs) -> int:
    if reclaim_weight == 0:
        return summary[(SIGNAL, window)]
    if reclaim_weight == 1:
        return summary[(RECLAIM2, window)]
    return legs[("big_no_stop", window)] + legs[("key_entry_signal", window)] + legs[("key_entry_reclaim2", window)]


def _curve_rows(variant: str, window: str, points, series: np.ndarray) -> list[dict[str, Any]]:
    peak = np.maximum.accumulate(series)
    return [{"variant": variant, "window": window, "date": point["date"], "point": point["point"], "equity_norm": float(equity), "drawdown": float(dd)} for point, equity, dd in zip(points, series, (peak - series) / peak)]


def _max_drawdown(series: np.ndarray) -> float:
    peak = np.maximum.accumulate(series)
    return float(np.max((peak - series) / peak))


def _sharpe(series: np.ndarray) -> float:
    returns = np.diff(series) / series[:-1]
    if len(returns) < 2 or float(np.std(returns, ddof=1)) == 0.0:
        return 0.0
    excess = float(np.mean(returns)) - 0.03 / 252
    return float(excess * 252 / (np.std(returns, ddof=1) * np.sqrt(252)))


def _write_outputs(out_dir: Path, rows, curves, args) -> None:
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "equity_curves.csv", curves)
    aggregates = feature_matrix._aggregate(rows)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "aggregates": aggregates, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", aggregates)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# KeyK Entry Confirmation Blend", "", "| variant | pf | payoff | ret | worst | dd | win+ | trades |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(f"| {row['variant']} | {row['window_profit_factor']:.2f} | {row['payoff_ratio']:.2f} | {row['avg_return']:.2%} | {row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | {row['positive_windows']}/{row['windows']} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
