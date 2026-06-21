from __future__ import annotations

import argparse
import csv
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import BigBullishStrategy

from run_big_bullish_entry_exit_matrix import BigBullishBacktestVariant, WINDOWS
from run_big_bullish_exit_sensitivity_matrix import ExitVariantStrategy
from run_big_bullish_liquidity_matrix import _filter_signal_index


ROOT = Path(__file__).resolve().parents[2]
RECIPES = ROOT / "artifacts/backtest/big_bullish_combined_summary/recipes.json"
BLENDS = (
    {"name": "stable_100", "weights": {"stable_default": 1.0}},
    {"name": "right_100", "weights": {"right_tail_research": 1.0}},
    {"name": "defensive_100", "weights": {"defensive_research": 1.0}},
    {"name": "stable70_right30", "weights": {"stable_default": 0.7, "right_tail_research": 0.3}},
    {"name": "stable50_right50", "weights": {"stable_default": 0.5, "right_tail_research": 0.5}},
    {"name": "stable70_defensive30", "weights": {"stable_default": 0.7, "defensive_research": 0.3}},
    {"name": "stable50_defensive50", "weights": {"stable_default": 0.5, "defensive_research": 0.5}},
    {"name": "stable50_right30_def20", "weights": {"stable_default": 0.5, "right_tail_research": 0.3, "defensive_research": 0.2}},
)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    recipes = {item["name"]: item for item in json.loads(RECIPES.read_text(encoding="utf-8"))["recipes"]}
    data = normalize_input_dates(load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=(args.limit or None)))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    run_cache = _run_recipes(recipes, data, all_days, args)
    rows = [_blend_row(blend, label, run_cache, args.initial_capital) for blend in BLENDS for label, _, _ in WINDOWS]
    curves = _blend_curves(run_cache, args.initial_capital)
    _write_outputs(out_dir, rows, curves, args)
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Blend big_bullish recipe equity curves.")
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_recipe_blend_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


def _run_recipes(recipes, data, all_days, args) -> dict[tuple[str, str], dict[str, Any]]:
    signal_cache: dict[str, dict] = {}
    out = {}
    for name, recipe in recipes.items():
        base = BigBullishStrategy(**recipe["entry"])
        key = json.dumps(recipe["entry"], sort_keys=True)
        if key not in signal_cache:
            signal_cache[key] = build_signal_index(base, data, all_days) or {}
        signal_index = _filter_signal_index(signal_cache[key], data, recipe["liquidity_filter"])
        strategy = _strategy_for(base, recipe)
        config = _config_for(recipe, args.initial_capital)
        for label, start, end in WINDOWS:
            result = BacktestEngine(config).run(strategy, data, start, end, trading_days=all_days, signal_index=signal_index)
            curve = _norm_curve(result, args.initial_capital)
            out[(name, label)] = {"curve": curve, "equity": [p["equity"] for p in curve], "trades": result.metrics.total_trades}
            logging.info("%s %s ret=%.2f%% dd=%.2f%%", name, label, result.metrics.total_return * 100, result.metrics.max_drawdown * 100)
    return out


def _strategy_for(base, recipe):
    exit_spec = recipe["exit"]
    if exit_spec["kind"] == "all_default":
        variant = {"name": "all_default", "stop": True, "lifecycle": True, "runner": True, "holding_days": 20}
        return BigBullishBacktestVariant(base, variant)
    if exit_spec["kind"] == "time":
        return ExitVariantStrategy(base, {"name": "time_60d", "max_days": int(exit_spec["holding_days"])})
    if exit_spec["kind"] == "zhixing_lifecycle":
        return ExitVariantStrategy(base, {"name": "lifecycle_60d", "max_days": int(exit_spec["holding_days"]), "lifecycle": True})
    raise ValueError(f"unsupported exit kind: {exit_spec['kind']}")


def _config_for(recipe, capital: float) -> BacktestConfig:
    portfolio = recipe["portfolio"]
    holding_days = int(recipe["exit"].get("holding_days", 999))
    if recipe["exit"]["kind"] in {"time", "zhixing_lifecycle"}:
        holding_days = 999
    return BacktestConfig(
        initial_capital=capital,
        max_positions=int(portfolio["max_positions"]),
        position_size=float(portfolio["position_size"]),
        holding_days=holding_days,
    )


def _norm_curve(result, initial_capital: float) -> list[dict[str, Any]]:
    start_date = str(result.equity_curve[0][0]).split()[0]
    points = [{"date": start_date, "point": "start", "equity": 1.0}]
    points.extend({"date": record.date, "point": "daily", "equity": float(record.equity) / initial_capital} for record in result.daily_records)
    final_date = str(result.equity_curve[-1][0]).split()[0]
    points.append({"date": final_date, "point": "final", "equity": float(result.equity_curve[-1][1]) / initial_capital})
    return points


def _blend_row(blend, window: str, run_cache, initial_capital: float) -> dict[str, Any]:
    series = None
    trades = 0
    for recipe, weight in blend["weights"].items():
        item = run_cache[(recipe, window)]
        arr = np.array(item["equity"], dtype=float) * float(weight)
        series = arr if series is None else series + arr
        trades += int(item["trades"])
    assert series is not None
    total_return = float(series[-1] - 1.0)
    drawdown = _max_drawdown(series)
    sharpe = _sharpe(series)
    return {
        "blend": blend["name"], "window": window,
        "weights": json.dumps(blend["weights"], ensure_ascii=False, sort_keys=True),
        "total_return": total_return, "max_drawdown": drawdown,
        "sharpe_ratio": sharpe, "total_trades": trades,
        "final_equity": float(series[-1] * initial_capital),
    }


def _max_drawdown(series) -> float:
    peak = np.maximum.accumulate(series)
    return float(np.max((peak - series) / peak))


def _sharpe(series) -> float:
    returns = np.diff(series) / series[:-1]
    if len(returns) < 2 or float(np.std(returns, ddof=1)) == 0.0:
        return 0.0
    excess = float(np.mean(returns)) - 0.03 / 252
    return float(excess * 252 / (np.std(returns, ddof=1) * np.sqrt(252)))


def _blend_curves(run_cache, initial_capital: float) -> list[dict[str, Any]]:
    rows = []
    for blend in BLENDS:
        for label, _, _ in WINDOWS:
            base = next(iter(blend["weights"]))
            dates = run_cache[(base, label)]["curve"]
            series = sum(np.array(run_cache[(name, label)]["equity"], dtype=float) * weight for name, weight in blend["weights"].items())
            peak = np.maximum.accumulate(series)
            for point, equity, drawdown in zip(dates, series, (peak - series) / peak):
                rows.append({"blend": blend["name"], "window": label, "date": point["date"], "point": point["point"], "equity_norm": float(equity), "equity": float(equity * initial_capital), "drawdown": float(drawdown)})
    return rows


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], curves: list[dict[str, Any]], args) -> None:
    with (out_dir / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    with (out_dir / "equity_curves.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(curves[0].keys()))
        writer.writeheader()
        writer.writerows(curves)
    payload = {"adjust": args.adjust, "blend_rows": rows, "aggregates": _aggregate(rows), "equity_curve_file": "equity_curves.csv"}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", payload["aggregates"])


def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for name in {row["blend"] for row in rows}:
        items = [row for row in rows if row["blend"] == name]
        returns = [float(i["total_return"]) for i in items]
        out.append({"blend": name, "positive_years": sum(r > 0 for r in returns), "windows": len(items), "avg_return": sum(returns) / len(returns), "worst_return": min(returns), "worst_drawdown": max(float(i["max_drawdown"]) for i in items), "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items), "trades": sum(int(i["total_trades"]) for i in items)})
    return sorted(out, key=lambda row: (row["positive_years"], row["avg_return"], -row["worst_drawdown"]), reverse=True)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# Big Bullish Recipe Blend Matrix", "", "| blend | years+ | ret | worst | dd | sharpe | trades |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(f"| {row['blend']} | {row['positive_years']}/{row['windows']} | {row['avg_return']:.2%} | {row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | {row['avg_sharpe']:.2f} | {row['trades']} |")
    lines.extend(["", "逐日组合净值与回撤见 `equity_curves.csv`；可视化面板见 `dashboard.html`。"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
