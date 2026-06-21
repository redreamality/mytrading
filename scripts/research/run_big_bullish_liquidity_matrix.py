from __future__ import annotations

import argparse
import csv
import json
import logging
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, filter_by_date, normalize_input_dates
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import BigBullishStrategy

from run_big_bullish_capacity_matrix import STRATEGY_VARIANTS
from run_big_bullish_entry_exit_matrix import BigBullishBacktestVariant, WINDOWS


LIQUIDITY_VARIANTS = (
    {"name": "none"},
    {"name": "avg_amount_50m", "min_avg_amount": 50_000_000.0},
    {"name": "avg_amount_100m", "min_avg_amount": 100_000_000.0},
    {"name": "avg_turnover_1pct", "min_avg_turnover": 1.0},
    {"name": "amount50m_turnover1pct", "min_avg_amount": 50_000_000.0, "min_avg_turnover": 1.0},
)
CAPACITY_BY_STRATEGY = {
    "stable_signal_all_default": {"max_positions": 5, "position_size": 0.20},
    "right_tail_hold2_time60": {"max_positions": 3, "position_size": 0.20},
    "compromise_hold2_no_stop": {"max_positions": 5, "position_size": 0.10},
}


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(
        MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=(args.limit or None),
    ))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    rows: list[dict[str, Any]] = []
    cache: dict[str, dict[date, list[str]]] = {}
    for spec in STRATEGY_VARIANTS:
        base = BigBullishStrategy(**spec["entry"])
        key = json.dumps(spec["entry"], sort_keys=True)
        if key not in cache:
            logging.info("precomputing %s", key)
            cache[key] = build_signal_index(base, data, all_days) or {}
        strategy = BigBullishBacktestVariant(base, spec["exit"])
        rows.extend(_run_strategy(spec, strategy, cache[key], data, all_days, args))
        _write_outputs(out_dir, rows, args)
    _write_outputs(out_dir, rows, args)
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run big_bullish liquidity filter matrix.")
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_liquidity_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


def _run_strategy(spec, strategy, signal_index, data, all_days, args) -> list[dict[str, Any]]:
    rows = []
    capacity = CAPACITY_BY_STRATEGY[spec["name"]]
    for liquidity in LIQUIDITY_VARIANTS:
        filtered = _filter_signal_index(signal_index, data, liquidity)
        signal_count = sum(len(codes) for codes in filtered.values())
        for label, start, end in WINDOWS:
            result = BacktestEngine(_config(args, spec["exit"], capacity)).run(
                strategy, data, start, end, trading_days=all_days, signal_index=filtered,
            )
            row = _row(spec, liquidity, capacity, signal_count, label, start, end, result)
            rows.append(row)
            logging.info(
                "%s/%s %s signals=%s ret=%.2f%% dd=%.2f%% trades=%s",
                spec["name"], liquidity["name"], label, signal_count,
                row["total_return"] * 100, row["max_drawdown"] * 100, row["total_trades"],
            )
    return rows


def _filter_signal_index(signal_index, data, rule) -> dict[date, list[str]]:
    if rule["name"] == "none":
        return {day: list(codes) for day, codes in signal_index.items()}
    out: dict[date, list[str]] = {}
    for day, codes in signal_index.items():
        kept = [code for code in codes if _passes_liquidity(data.get(code), day, rule)]
        if kept:
            out[day] = kept
    return out


def _passes_liquidity(df: pd.DataFrame | None, day: date, rule) -> bool:
    if df is None or df.empty:
        return False
    hist = filter_by_date(df, day, "le").tail(20)
    if hist.empty:
        return False
    min_amount = rule.get("min_avg_amount")
    if min_amount is not None:
        if "amount" not in hist.columns or float(hist["amount"].mean()) < float(min_amount):
            return False
    min_turnover = rule.get("min_avg_turnover")
    if min_turnover is not None:
        if "turnover_rate" not in hist.columns or float(hist["turnover_rate"].mean()) < float(min_turnover):
            return False
    return True


def _config(args, exit_spec, capacity) -> BacktestConfig:
    return BacktestConfig(
        initial_capital=args.initial_capital,
        max_positions=int(capacity["max_positions"]),
        position_size=float(capacity["position_size"]),
        holding_days=int(exit_spec["holding_days"]),
    )


def _row(spec, liquidity, capacity, signal_count, label, start, end, result) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    return {
        "strategy_variant": spec["name"],
        "liquidity_variant": liquidity["name"],
        "max_positions": capacity["max_positions"],
        "position_size": capacity["position_size"],
        "signals_all_windows": signal_count,
        "window": label,
        "start": start,
        "end": end,
        "total_return": metrics["total_return"],
        "max_drawdown": metrics["max_drawdown"],
        "sharpe_ratio": metrics["sharpe_ratio"],
        "total_trades": metrics["total_trades"],
        "win_rate": metrics["win_rate"],
    }


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], args) -> None:
    if not rows:
        return
    with (out_dir / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    payload = {"generated_at": datetime.now().isoformat(), "adjust": args.adjust, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", rows)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# Big Bullish Liquidity Matrix", "", "| strategy | liquidity | years+ | ret | worst | dd | sharpe | trades | signals |"]
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in _aggregate(rows):
        lines.append(
            f"| {row['strategy_variant']} | {row['liquidity_variant']} | "
            f"{row['positive_years']}/{row['windows']} | {row['avg_return']:.2%} | "
            f"{row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | "
            f"{row['avg_sharpe']:.2f} | {row['trades']} | {row['signals']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["strategy_variant"], row["liquidity_variant"]), []).append(row)
    out = []
    for (strategy, liquidity), items in grouped.items():
        returns = [float(i["total_return"]) for i in items]
        out.append({
            "strategy_variant": strategy, "liquidity_variant": liquidity,
            "windows": len(items), "positive_years": sum(v > 0 for v in returns),
            "avg_return": sum(returns) / len(returns), "worst_return": min(returns),
            "worst_drawdown": max(float(i["max_drawdown"]) for i in items),
            "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items),
            "trades": sum(int(i["total_trades"]) for i in items),
            "signals": max(int(i["signals_all_windows"]) for i in items),
        })
    return sorted(out, key=lambda item: (item["positive_years"], item["avg_return"], -item["worst_drawdown"]), reverse=True)


if __name__ == "__main__":
    raise SystemExit(main())
