from __future__ import annotations

import argparse
import csv
import json
import logging
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import run_big_bullish_recipe_blend_matrix as recipe_matrix
from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import BigBullishStrategy, get_strategy


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    windows = _rolling_windows(args.start, args.end, args.months)
    data = normalize_input_dates(load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=(args.limit or None)))
    all_days = collect_trading_days(data, parse_date(args.start), parse_date(args.end))
    key_strategy = _key_strategy()
    big_strategy, big_config, big_signal_index = _big_bullish_defensive(data, all_days, args)
    key_signal_index = build_signal_index(key_strategy, data, all_days)
    rows, curves = _run_windows(windows, data, all_days, key_strategy, key_signal_index, big_strategy, big_signal_index, big_config, args)
    _write_outputs(out_dir, rows, curves, args, windows)
    print(json.dumps({"out_dir": str(out_dir), "windows": len(windows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Walk-forward key_k plus big_bullish defensive sleeve.")
    parser.add_argument("--output", default="artifacts/backtest/keyk_big_bullish_sleeve_walkforward")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2026-05-08")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--sleeve-weight", type=float, default=0.30)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


def _rolling_windows(start: str, end: str, months: int) -> list[tuple[str, str, str]]:
    end_ts = pd.Timestamp(end)
    windows = []
    for start_ts in pd.date_range(start=start, end=end, freq="MS"):
        stop_ts = start_ts + pd.DateOffset(months=months) - pd.DateOffset(days=1)
        if stop_ts > end_ts:
            break
        label = f"{start_ts:%Y%m}_{stop_ts:%Y%m}"
        windows.append((label, start_ts.date().isoformat(), stop_ts.date().isoformat()))
    return windows


def _key_strategy():
    config = load_strategies_config().get("zhixing_b2_key_k", {})
    return get_strategy("zhixing_b2_key_k", **config.get("params", {}))


def _big_bullish_defensive(data, all_days, args):
    recipes = json.loads(recipe_matrix.RECIPES.read_text(encoding="utf-8"))["recipes"]
    recipe = next(item for item in recipes if item["name"] == "defensive_research")
    base = BigBullishStrategy(**recipe["entry"])
    signal_index = build_signal_index(base, data, all_days) or {}
    signal_index = recipe_matrix._filter_signal_index(signal_index, data, recipe["liquidity_filter"])
    return recipe_matrix._strategy_for(base, recipe), recipe_matrix._config_for(recipe, args.initial_capital), signal_index


def _run_windows(windows, data, all_days, key_strategy, key_signal_index, big_strategy, big_signal_index, big_config, args):
    rows = []
    curves = []
    key_config = BacktestConfig(initial_capital=args.initial_capital, max_positions=5, position_size=0.2, holding_days=5)
    for label, start, end in windows:
        key = BacktestEngine(key_config).run(key_strategy, data, start, end, trading_days=all_days, signal_index=key_signal_index)
        big = BacktestEngine(big_config).run(big_strategy, data, start, end, trading_days=all_days, signal_index=big_signal_index)
        points, combo = _blend_curves(_norm_curve(key, args.initial_capital), _norm_curve(big, args.initial_capital), args.sleeve_weight)
        rows.extend([_result_row("key_k", label, start, end, key), _result_row("big_bullish_defensive", label, start, end, big), _combo_row(label, start, end, combo, key, big, args)])
        curves.extend(_curve_rows(label, points, combo))
        logging.info("%s combo ret=%.2f%% dd=%.2f%%", label, (combo[-1] - 1.0) * 100, _max_drawdown(combo) * 100)
    return rows, curves


def _norm_curve(result, initial_capital: float) -> list[dict[str, Any]]:
    points = [{"date": str(result.equity_curve[0][0]).split()[0], "point": "start", "equity": 1.0}]
    points.extend({"date": item.date, "point": "daily", "equity": float(item.equity) / initial_capital} for item in result.daily_records)
    points.append({"date": str(result.equity_curve[-1][0]).split()[0], "point": "final", "equity": float(result.equity_curve[-1][1]) / initial_capital})
    return points


def _blend_curves(core_curve, sleeve_curve, sleeve_weight: float) -> tuple[list[dict[str, str]], np.ndarray]:
    points = _merged_points(core_curve, sleeve_curve)
    keys = [(point["date"], point["point"]) for point in points]
    core = _align(core_curve, keys)
    sleeve = _align(sleeve_curve, keys)
    return points, core * (1.0 - sleeve_weight) + sleeve * sleeve_weight


def _merged_points(*curves) -> list[dict[str, str]]:
    by_key = {(point["date"], point["point"]): {"date": point["date"], "point": point["point"]} for curve in curves for point in curve}
    return [by_key[key] for key in sorted(by_key, key=lambda k: (k[0], 0 if k[1] == "start" else 1, k[1]))]


def _align(curve, keys) -> np.ndarray:
    values = {(point["date"], point["point"]): float(point["equity"]) for point in curve}
    current = 1.0
    out = []
    for key in keys:
        current = values.get(key, current)
        out.append(current)
    return np.array(out, dtype=float)


def _result_row(name: str, label: str, start: str, end: str, result) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    return {"strategy": name, "window": label, "start": start, "end": end, "total_return": metrics["total_return"], "max_drawdown": metrics["max_drawdown"], "sharpe_ratio": metrics["sharpe_ratio"], "total_trades": metrics["total_trades"]}


def _combo_row(label: str, start: str, end: str, series: np.ndarray, key, big, args) -> dict[str, Any]:
    return {"strategy": f"key_k_plus_big_bullish_{int(args.sleeve_weight * 100)}pct", "window": label, "start": start, "end": end, "total_return": float(series[-1] - 1.0), "max_drawdown": _max_drawdown(series), "sharpe_ratio": _sharpe(series), "total_trades": key.metrics.total_trades + big.metrics.total_trades}


def _curve_rows(label: str, points, series: np.ndarray) -> list[dict[str, Any]]:
    peak = np.maximum.accumulate(series)
    return [{"strategy": "combo", "window": label, "date": point["date"], "point": point["point"], "equity_norm": float(equity), "drawdown": float(drawdown)} for point, equity, drawdown in zip(points, series, (peak - series) / peak)]


def _max_drawdown(series: np.ndarray) -> float:
    peak = np.maximum.accumulate(series)
    return float(np.max((peak - series) / peak))


def _sharpe(series: np.ndarray) -> float:
    returns = np.diff(series) / series[:-1]
    if len(returns) < 2 or float(np.std(returns, ddof=1)) == 0.0:
        return 0.0
    return float((float(np.mean(returns)) - 0.03 / 252) * 252 / (np.std(returns, ddof=1) * np.sqrt(252)))


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], curves: list[dict[str, Any]], args, windows) -> None:
    _write_csv(out_dir / "summary.csv", rows)
    _write_csv(out_dir / "equity_curves.csv", curves)
    aggregates = _aggregate(rows)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "windows": windows, "aggregates": aggregates, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", aggregates)


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for strategy in sorted({row["strategy"] for row in rows}):
        items = [row for row in rows if row["strategy"] == strategy]
        returns = [float(item["total_return"]) for item in items]
        out.append({"strategy": strategy, "positive_windows": sum(r > 0 for r in returns), "windows": len(items), "avg_return": sum(returns) / len(returns), "worst_return": min(returns), "worst_drawdown": max(float(i["max_drawdown"]) for i in items), "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items), "trades": sum(int(i["total_trades"]) for i in items)})
    return sorted(out, key=lambda row: (row["positive_windows"], row["avg_return"], -row["worst_drawdown"]), reverse=True)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# KeyK Big Bullish Sleeve Walk-Forward", "", "| strategy | win+ | ret | worst | dd | sharpe | trades |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(f"| {row['strategy']} | {row['positive_windows']}/{row['windows']} | {row['avg_return']:.2%} | {row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | {row['avg_sharpe']:.2f} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
