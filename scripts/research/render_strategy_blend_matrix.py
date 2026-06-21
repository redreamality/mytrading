from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import numpy as np


DEFAULT_BLENDS = (
    {"name": "bbi_100", "weights": {"bbi_kdj": 1.0}},
    {"name": "eager_100", "weights": {"zhixing_b2_eager_move": 1.0}},
    {"name": "keyk_100", "weights": {"zhixing_b2_key_k": 1.0}},
    {"name": "bbi50_eager50", "weights": {"bbi_kdj": 0.5, "zhixing_b2_eager_move": 0.5}},
    {"name": "bbi50_key50", "weights": {"bbi_kdj": 0.5, "zhixing_b2_key_k": 0.5}},
    {"name": "eager50_key50", "weights": {"zhixing_b2_eager_move": 0.5, "zhixing_b2_key_k": 0.5}},
    {"name": "bbi40_eager40_key20", "weights": {"bbi_kdj": 0.4, "zhixing_b2_eager_move": 0.4, "zhixing_b2_key_k": 0.2}},
)


def main() -> int:
    args = _parse_args()
    matrix_dir = Path(args.matrix)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = _read_csv(matrix_dir / "summary.csv")
    reports = _load_reports(matrix_dir, rows)
    blends = _blend_specs(args.blends, args.blends_file)
    summary = [_blend_row(blend, window, reports) for blend in blends for window in _windows(rows)]
    curves = _blend_curves(blends, reports)
    _write_outputs(out_dir, summary, curves, matrix_dir)
    print(json.dumps({"out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Blend strategy window matrix equity curves.")
    parser.add_argument("--matrix", default="artifacts/backtest/unified_window_matrix")
    parser.add_argument("--output", default="artifacts/backtest/unified_strategy_blend_matrix")
    parser.add_argument("--blends", default="")
    parser.add_argument("--blends-file", default="")
    return parser.parse_args()


def _blend_specs(raw: str, file_path: str = "") -> list[dict[str, Any]]:
    if file_path:
        raw = Path(file_path).read_text(encoding="utf-8")
    if not raw:
        return list(DEFAULT_BLENDS)
    return json.loads(raw)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _windows(rows: list[dict[str, str]]) -> list[str]:
    return list(dict.fromkeys(row["window"] for row in rows))


def _load_reports(matrix_dir: Path, rows: list[dict[str, str]]) -> dict[tuple[str, str], dict[str, Any]]:
    out = {}
    for row in rows:
        path = Path(row["json_path"])
        if not path.is_absolute():
            path = matrix_dir.parent.parent.parent / path
        report = json.loads(path.read_text(encoding="utf-8"))
        out[(row["strategy"], row["window"])] = {
            "curve": _norm_curve(report),
            "trades": int(row["total_trades"]),
        }
    return out


def _norm_curve(report: dict[str, Any]) -> list[dict[str, Any]]:
    raw = report.get("equity_curve", [])
    if not raw:
        return [{"date": report["period"]["start"], "point": "start", "equity": 1.0}]
    start = float(raw[0]["equity"])
    out = []
    for item in raw:
        text = str(item["date"])
        parts = text.split()
        out.append({
            "date": parts[0],
            "point": parts[1] if len(parts) > 1 else "daily",
            "equity": float(item["equity"]) / start,
        })
    return out


def _blend_row(blend, window: str, reports) -> dict[str, Any]:
    _, series, trades = _series_for(blend, window, reports)
    return {
        "blend": blend["name"],
        "window": window,
        "weights": json.dumps(blend["weights"], ensure_ascii=False, sort_keys=True),
        "total_return": float(series[-1] - 1.0),
        "max_drawdown": _max_drawdown(series),
        "sharpe_ratio": _sharpe(series),
        "total_trades": trades,
    }


def _series_for(blend, window: str, reports) -> tuple[list[dict[str, Any]], np.ndarray, int]:
    curves = []
    weighted = []
    trades = 0
    for strategy, weight in blend["weights"].items():
        item = reports[(strategy, window)]
        curves.append(item["curve"])
        weighted.append((item["curve"], float(weight)))
        trades += int(item["trades"])
    points = _merged_points(curves)
    keys = [(p["date"], p["point"]) for p in points]
    series = np.zeros(len(points), dtype=float)
    for curve, weight in weighted:
        values = {(p["date"], p["point"]): float(p["equity"]) for p in curve}
        current = 1.0
        aligned = []
        for key in keys:
            current = values.get(key, current)
            aligned.append(current)
        series += np.array(aligned, dtype=float) * weight
    return points, series, trades


def _merged_points(curves) -> list[dict[str, Any]]:
    by_key = {}
    for curve in curves:
        for point in curve:
            by_key[(point["date"], point["point"])] = {"date": point["date"], "point": point["point"]}
    return [by_key[key] for key in sorted(by_key, key=lambda k: (k[0], 0 if k[1] == "start" else 1, k[1]))]


def _blend_curves(blends, reports) -> list[dict[str, Any]]:
    rows = []
    windows = sorted({window for _, window in reports})
    for blend in blends:
        for window in windows:
            points, series, _ = _series_for(blend, window, reports)
            peak = np.maximum.accumulate(series)
            for point, equity, drawdown in zip(points, series, (peak - series) / peak):
                rows.append({"blend": blend["name"], "window": window, "date": point["date"], "point": point["point"], "equity_norm": float(equity), "drawdown": float(drawdown)})
    return rows


def _max_drawdown(series: np.ndarray) -> float:
    peak = np.maximum.accumulate(series)
    return float(np.max((peak - series) / peak))


def _sharpe(series: np.ndarray) -> float:
    returns = np.diff(series) / series[:-1]
    if len(returns) < 2 or float(np.std(returns, ddof=1)) == 0.0:
        return 0.0
    excess = float(np.mean(returns)) - 0.03 / 252
    return float(excess * 252 / (np.std(returns, ddof=1) * np.sqrt(252)))


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], curves: list[dict[str, Any]], matrix_dir: Path) -> None:
    _write_csv(out_dir / "summary.csv", rows)
    _write_csv(out_dir / "equity_curves.csv", curves)
    aggregates = _aggregate(rows)
    payload = {"source_matrix": str(matrix_dir), "rows": rows, "aggregates": aggregates, "equity_curve_file": "equity_curves.csv"}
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
    lines = ["# Unified Strategy Blend Matrix", "", "| blend | win+ | ret | worst | dd | sharpe | trades |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(f"| {row['blend']} | {row['positive_windows']}/{row['windows']} | {row['avg_return']:.2%} | {row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | {row['avg_sharpe']:.2f} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
