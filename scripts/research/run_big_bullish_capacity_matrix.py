from __future__ import annotations

import argparse
import csv
import json
import logging
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import BigBullishStrategy

from run_big_bullish_entry_exit_matrix import BigBullishBacktestVariant, WINDOWS


STRATEGY_VARIANTS = (
    {
        "name": "stable_signal_all_default",
        "entry": {"entry_confirm_days": 0},
        "exit": {"name": "all_default", "stop": True, "lifecycle": True, "runner": True, "holding_days": 20},
    },
    {
        "name": "right_tail_hold2_time60",
        "entry": {"entry_confirm_days": 2, "entry_low_buffer": 0.98},
        "exit": {"name": "time_60d", "stop": False, "lifecycle": False, "runner": False, "holding_days": 60},
    },
    {
        "name": "compromise_hold2_no_stop",
        "entry": {"entry_confirm_days": 2, "entry_low_buffer": 0.98},
        "exit": {"name": "no_strategy_stop", "stop": False, "lifecycle": True, "runner": True, "holding_days": 20},
    },
)

CAPACITY_VARIANTS = (
    {"name": "cap5_size20", "max_positions": 5, "position_size": 0.20},
    {"name": "cap3_size20", "max_positions": 3, "position_size": 0.20},
    {"name": "cap2_size20", "max_positions": 2, "position_size": 0.20},
    {"name": "cap5_size10", "max_positions": 5, "position_size": 0.10},
    {"name": "cap3_size10", "max_positions": 3, "position_size": 0.10},
)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(
        MarketDataPaths(Path(args.data_root)),
        adjust=args.adjust,
        limit=(args.limit or None),
    ))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    rows: list[dict[str, Any]] = []
    signal_cache: dict[str, dict] = {}
    for spec in STRATEGY_VARIANTS:
        base = BigBullishStrategy(**spec["entry"])
        entry_key = json.dumps(spec["entry"], sort_keys=True)
        if entry_key not in signal_cache:
            logging.info("precomputing %s", entry_key)
            signal_cache[entry_key] = build_signal_index(base, data, all_days) or {}
        strategy = BigBullishBacktestVariant(base, spec["exit"])
        rows.extend(_run_variant(spec, strategy, signal_cache[entry_key], data, all_days, args))
        _write_outputs(out_dir, rows, args)
    _write_outputs(out_dir, rows, args)
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run big_bullish capacity/position matrix.")
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_capacity_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


def _run_variant(spec, strategy, signal_index, data, all_days, args) -> list[dict[str, Any]]:
    rows = []
    for capacity in CAPACITY_VARIANTS:
        for label, start, end in WINDOWS:
            result = BacktestEngine(_config(args, spec["exit"], capacity)).run(
                strategy, data, start, end, trading_days=all_days, signal_index=signal_index,
            )
            row = _row(spec, capacity, label, start, end, result)
            rows.append(row)
            logging.info(
                "%s/%s %s ret=%.2f%% dd=%.2f%% trades=%s",
                spec["name"], capacity["name"], label,
                row["total_return"] * 100, row["max_drawdown"] * 100, row["total_trades"],
            )
    return rows


def _config(args, exit_spec, capacity) -> BacktestConfig:
    return BacktestConfig(
        initial_capital=args.initial_capital,
        max_positions=int(capacity["max_positions"]),
        position_size=float(capacity["position_size"]),
        holding_days=int(exit_spec["holding_days"]),
    )


def _row(spec, capacity, label, start, end, result) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    return {
        "strategy_variant": spec["name"],
        "entry_confirm_days": spec["entry"].get("entry_confirm_days", 0),
        "exit_variant": spec["exit"]["name"],
        "capacity_variant": capacity["name"],
        "max_positions": capacity["max_positions"],
        "position_size": capacity["position_size"],
        "window": label,
        "start": start,
        "end": end,
        "total_return": metrics["total_return"],
        "annualized_return": metrics["annualized_return"],
        "max_drawdown": metrics["max_drawdown"],
        "sharpe_ratio": metrics["sharpe_ratio"],
        "total_trades": metrics["total_trades"],
        "win_rate": metrics["win_rate"],
        "profit_factor": metrics["profit_factor"],
        "avg_holding_days": metrics["avg_holding_days"],
    }


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], args) -> None:
    if not rows:
        return
    with (out_dir / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    payload = {
        "generated_at": datetime.now().isoformat(),
        "adjust": args.adjust,
        "windows": WINDOWS,
        "strategy_variants": STRATEGY_VARIANTS,
        "capacity_variants": CAPACITY_VARIANTS,
        "rows": rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", rows)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# Big Bullish Capacity Matrix", "", "| strategy | capacity | years+ | ret | worst | dd | sharpe | trades |"]
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in _aggregate(rows):
        lines.append(
            f"| {row['strategy_variant']} | {row['capacity_variant']} | "
            f"{row['positive_years']}/{row['windows']} | {row['avg_return']:.2%} | "
            f"{row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | "
            f"{row['avg_sharpe']:.2f} | {row['trades']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["strategy_variant"], row["capacity_variant"]), []).append(row)
    out = []
    for (strategy, capacity), items in grouped.items():
        returns = [float(i["total_return"]) for i in items]
        drawdowns = [float(i["max_drawdown"]) for i in items]
        sharpes = [float(i["sharpe_ratio"]) for i in items]
        out.append({
            "strategy_variant": strategy,
            "capacity_variant": capacity,
            "windows": len(items),
            "positive_years": sum(value > 0 for value in returns),
            "avg_return": sum(returns) / len(returns),
            "worst_return": min(returns),
            "worst_drawdown": max(drawdowns),
            "avg_sharpe": sum(sharpes) / len(sharpes),
            "trades": sum(int(i["total_trades"]) for i in items),
        })
    return sorted(out, key=lambda item: (item["positive_years"], item["avg_return"], -item["worst_drawdown"]), reverse=True)


if __name__ == "__main__":
    raise SystemExit(main())
