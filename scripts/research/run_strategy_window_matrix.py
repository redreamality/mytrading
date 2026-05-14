from __future__ import annotations

import argparse
import csv
import json
import logging
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.report import generate_json_report
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy


WINDOWS = (
    ("2024H1", "2024-01-01", "2024-06-30"),
    ("2024H2", "2024-07-01", "2024-12-31"),
    ("2025H1", "2025-01-01", "2025-06-30"),
    ("2025H2", "2025-07-01", "2025-12-31"),
    ("2026YTD", "2026-01-01", "2026-05-08"),
)

DEFAULT_STRATEGIES = (
    "bbi_kdj",
    "zhixing_b2_eager_move",
    "zhixing_b2_eager_double30",
    "zhixing_b2_eager_double30_active",
    "zhixing_b2_key_k",
    "zhixing_b2_quality_suite",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run fixed-window strategy matrix.")
    parser.add_argument("--strategies", default=",".join(DEFAULT_STRATEGIES))
    parser.add_argument("--output", default="artifacts/backtest/unified_window_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--position-size", type=float, default=0.2)
    parser.add_argument("--holding-days", type=int, default=5)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(
        MarketDataPaths(Path(args.data_root)),
        adjust=args.adjust,
        limit=(args.limit or None),
    ))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    rows: list[dict[str, Any]] = []
    for name in _strategy_names(args.strategies):
        rows.extend(_run_strategy(name, data, all_days, args, out_dir))
        _write_outputs(out_dir, rows, args)
    return 0


def _strategy_names(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _run_strategy(name: str, data: dict, all_days: list[date], args, out_dir: Path) -> list[dict[str, Any]]:
    config = load_strategies_config().get(name, {})
    strategy = get_strategy(name, **config.get("params", {}))
    logging.info("precomputing %s", name)
    signal_index = build_signal_index(strategy, data, all_days)
    if signal_index is None:
        logging.warning("%s has no precompute_signals; windows will use slow path", name)
    rows = []
    for label, start, end in WINDOWS:
        result = BacktestEngine(_backtest_config(args)).run(
            strategy,
            data,
            start,
            end,
            trading_days=all_days,
            signal_index=signal_index,
        )
        path = out_dir / name / f"{name}_{label}_{start}_{end}.json"
        generate_json_report(
            metrics=result.metrics,
            strategy_name=name,
            start_date=start,
            end_date=end,
            trades=[trade.to_dict() for trade in result.trades],
            output_path=path,
            equity_curve=result.equity_curve,
        )
        row = _row(name, label, start, end, result, path)
        rows.append(row)
        logging.info(
            "%s %s return=%.2f%% dd=%.2f%% sharpe=%.2f trades=%s",
            name,
            label,
            row["total_return"] * 100,
            row["max_drawdown"] * 100,
            row["sharpe_ratio"],
            row["total_trades"],
        )
    return rows


def _backtest_config(args) -> BacktestConfig:
    return BacktestConfig(
        initial_capital=args.initial_capital,
        max_positions=args.max_positions,
        position_size=args.position_size,
        holding_days=args.holding_days,
    )


def _row(name: str, label: str, start: str, end: str, result, path: Path) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    return {
        "strategy": name,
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
        "json_path": str(path),
    }


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], args) -> None:
    fields = list(rows[0].keys()) if rows else []
    if fields:
        with (out_dir / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    payload = {
        "generated_at": datetime.now().isoformat(),
        "windows": [{"label": label, "start": start, "end": end} for label, start, end in WINDOWS],
        "strategies": _strategy_names(args.strategies),
        "rows": rows,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_readme(out_dir / "README.md", rows)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# Unified Strategy Window Matrix", ""]
    lines += [
        "| strategy | window | return | dd | sharpe | trades | win | pf |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            f"| `{row['strategy']}` | {row['window']} | {row['total_return']:.2%} | "
            f"{row['max_drawdown']:.2%} | {row['sharpe_ratio']:.2f} | "
            f"{row['total_trades']} | {row['win_rate']:.2%} | {row['profit_factor']:.2f} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
