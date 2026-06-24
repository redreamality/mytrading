from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import numpy as np


CORE_BLENDS = ("bbi0_eager2_key8", "bbi0_eager1_key9", "bbi0_eager0_key10", "bbi0_eager10_key0")
SLEEVE_BLENDS = ("stable50_right30_def20", "defensive_100", "stable50_defensive50")
SLEEVE_WEIGHTS = (0.1, 0.2, 0.3)


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    core_curves = _read_curves(Path(args.core_curves))
    sleeve_curves = _read_curves(Path(args.sleeve_curves))
    core_summary = _read_summary(Path(args.core_summary))
    sleeve_summary = _read_summary(Path(args.sleeve_summary))
    rows = []
    curves = []
    for core in CORE_BLENDS:
        for sleeve in SLEEVE_BLENDS:
            for sleeve_weight in SLEEVE_WEIGHTS:
                spec = _spec(core, sleeve, sleeve_weight)
                for window in _windows(core_curves, core):
                    points, series = _blend_series(core_curves[(core, window)], sleeve_curves[(sleeve, window)], sleeve_weight)
                    rows.append(_row(spec, window, series, core_summary, sleeve_summary))
                    curves.extend(_curve_rows(spec, window, points, series))
    _write_outputs(out_dir, rows, curves, args)
    print(json.dumps({"out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Blend unified strategy core curves with big_bullish sleeves.")
    parser.add_argument("--core-curves", default="artifacts/backtest/unified_strategy_blend_grid/equity_curves.csv")
    parser.add_argument("--core-summary", default="artifacts/backtest/unified_strategy_blend_grid/summary.csv")
    parser.add_argument("--sleeve-curves", default="artifacts/backtest/big_bullish_recipe_blend_unified/equity_curves.csv")
    parser.add_argument("--sleeve-summary", default="artifacts/backtest/big_bullish_recipe_blend_unified/summary.csv")
    parser.add_argument("--output", default="artifacts/backtest/unified_strategy_with_big_bullish_sleeve")
    return parser.parse_args()


def _read_curves(path: Path) -> dict[tuple[str, str], list[dict[str, Any]]]:
    out: dict[tuple[str, str], list[dict[str, Any]]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            out.setdefault((row["blend"], row["window"]), []).append({
                "date": row["date"],
                "point": row["point"],
                "equity": float(row["equity_norm"]),
            })
    return out


def _read_summary(path: Path) -> dict[tuple[str, str], int]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {(row["blend"], row["window"]): int(row["total_trades"]) for row in csv.DictReader(f)}


def _windows(curves: dict[tuple[str, str], list[dict[str, Any]]], blend: str) -> list[str]:
    return sorted(window for name, window in curves if name == blend)


def _spec(core: str, sleeve: str, sleeve_weight: float) -> dict[str, Any]:
    return {
        "blend": f"{core}__plus__{sleeve}_{int(sleeve_weight * 100)}pct",
        "core": core,
        "sleeve": sleeve,
        "core_weight": 1.0 - sleeve_weight,
        "sleeve_weight": sleeve_weight,
    }


def _blend_series(core_curve, sleeve_curve, sleeve_weight: float) -> tuple[list[dict[str, str]], np.ndarray]:
    points = _merged_points(core_curve, sleeve_curve)
    keys = [(point["date"], point["point"]) for point in points]
    core = _align(core_curve, keys)
    sleeve = _align(sleeve_curve, keys)
    return points, core * (1.0 - sleeve_weight) + sleeve * sleeve_weight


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


def _row(spec, window: str, series: np.ndarray, core_summary, sleeve_summary) -> dict[str, Any]:
    return {
        **spec,
        "window": window,
        "total_return": float(series[-1] - 1.0),
        "max_drawdown": _max_drawdown(series),
        "sharpe_ratio": _sharpe(series),
        "total_trades": core_summary[(spec["core"], window)] + sleeve_summary[(spec["sleeve"], window)],
    }


def _curve_rows(spec, window: str, points, series: np.ndarray) -> list[dict[str, Any]]:
    peak = np.maximum.accumulate(series)
    return [
        {"blend": spec["blend"], "window": window, "date": point["date"], "point": point["point"], "equity_norm": float(equity), "drawdown": float(drawdown)}
        for point, equity, drawdown in zip(points, series, (peak - series) / peak)
    ]


def _max_drawdown(series: np.ndarray) -> float:
    peak = np.maximum.accumulate(series)
    return float(np.max((peak - series) / peak))


def _sharpe(series: np.ndarray) -> float:
    returns = np.diff(series) / series[:-1]
    if len(returns) < 2 or float(np.std(returns, ddof=1)) == 0.0:
        return 0.0
    excess = float(np.mean(returns)) - 0.03 / 252
    return float(excess * 252 / (np.std(returns, ddof=1) * np.sqrt(252)))


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], curves: list[dict[str, Any]], args) -> None:
    _write_csv(out_dir / "summary.csv", rows)
    _write_csv(out_dir / "equity_curves.csv", curves)
    aggregates = _aggregate(rows)
    payload = {"inputs": vars(args), "aggregates": aggregates, "rows": rows, "equity_curve_file": "equity_curves.csv"}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", aggregates)


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for blend in sorted({row["blend"] for row in rows}):
        items = [row for row in rows if row["blend"] == blend]
        returns = [float(item["total_return"]) for item in items]
        out.append({"blend": blend, "positive_windows": sum(r > 0 for r in returns), "windows": len(items), "avg_return": sum(returns) / len(returns), "worst_return": min(returns), "worst_drawdown": max(float(i["max_drawdown"]) for i in items), "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items), "trades": sum(int(i["total_trades"]) for i in items)})
    return sorted(out, key=lambda row: (row["positive_windows"], row["avg_return"], -row["worst_drawdown"]), reverse=True)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# Unified Strategy With Big Bullish Sleeve", "", "| blend | win+ | ret | worst | dd | sharpe | trades |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(f"| {row['blend']} | {row['positive_windows']}/{row['windows']} | {row['avg_return']:.2%} | {row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | {row['avg_sharpe']:.2f} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
