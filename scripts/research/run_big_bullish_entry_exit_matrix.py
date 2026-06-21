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

WINDOWS = (
    ("2020", "2020-01-01", "2020-12-31"),
    ("2021", "2021-01-01", "2021-12-31"),
    ("2022", "2022-01-01", "2022-12-31"),
    ("2023", "2023-01-01", "2023-12-31"),
    ("2024", "2024-01-01", "2024-12-31"),
)
ENTRY_VARIANTS = (
    {"name": "signal_close", "entry_confirm_days": 0},
    {"name": "hold_low_2d", "entry_confirm_days": 2, "entry_low_buffer": 0.98},
    {"name": "hold_low_3d_reclaim", "entry_confirm_days": 3, "entry_low_buffer": 0.98, "entry_require_reclaim_close": True},
)
EXIT_VARIANTS = (
    {"name": "all_default", "stop": True, "lifecycle": True, "runner": True, "holding_days": 20},
    {"name": "no_yellow_lifecycle", "stop": True, "lifecycle": False, "runner": True, "holding_days": 20},
    {"name": "no_strategy_stop", "stop": False, "lifecycle": True, "runner": True, "holding_days": 20},
    {"name": "time_20d", "stop": False, "lifecycle": False, "runner": False, "holding_days": 20},
    {"name": "time_60d", "stop": False, "lifecycle": False, "runner": False, "holding_days": 60},
)


class BigBullishBacktestVariant:
    def __init__(self, base: BigBullishStrategy, exit_variant: dict[str, Any]) -> None:
        self.base = base
        self.exit_variant = exit_variant
        self.name = f"{base.name}_{base.params['entry_confirm_days']}d_{exit_variant['name']}"
        self.description = f"{base.description} + {exit_variant['name']}"

    def __getattr__(self, name: str):
        return getattr(self.base, name)

    def get_stop_loss(self):
        return self.base.get_stop_loss() if self.exit_variant["stop"] else None

    def get_profit_runner(self):
        return self.base.get_profit_runner() if self.exit_variant["runner"] else None

    def get_entry_context(self, hist):
        context = self.base.get_entry_context(hist)
        context["use_zhixing_lifecycle"] = bool(self.exit_variant["lifecycle"])
        context["exit_variant"] = self.exit_variant["name"]
        return context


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
    for entry in ENTRY_VARIANTS:
        rows.extend(_run_entry(entry, data, all_days, args, out_dir))
        _write_outputs(out_dir, rows, args)
    _write_outputs(out_dir, rows, args)
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run big_bullish entry/exit backtest matrix.")
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_entry_exit_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--position-size", type=float, default=0.2)
    return parser.parse_args()


def _run_entry(entry, data, all_days, args, out_dir: Path) -> list[dict[str, Any]]:
    base = BigBullishStrategy(**{k: v for k, v in entry.items() if k != "name"})
    logging.info("precomputing %s", entry["name"])
    signal_index = build_signal_index(base, data, all_days) or {}
    signal_count = sum(len(codes) for codes in signal_index.values())
    rows = []
    for exit_variant in EXIT_VARIANTS:
        strategy = BigBullishBacktestVariant(base, exit_variant)
        for label, start, end in WINDOWS:
            result = BacktestEngine(_config(args, exit_variant)).run(
                strategy, data, start, end, trading_days=all_days, signal_index=signal_index,
            )
            row = _row(entry["name"], exit_variant["name"], signal_count, label, start, end, result)
            rows.append(row)
            logging.info(
                "%s/%s %s ret=%.2f%% dd=%.2f%% sharpe=%.2f trades=%s",
                entry["name"], exit_variant["name"], label,
                row["total_return"] * 100, row["max_drawdown"] * 100,
                row["sharpe_ratio"], row["total_trades"],
            )
    return rows


def _config(args, exit_variant) -> BacktestConfig:
    return BacktestConfig(
        initial_capital=args.initial_capital,
        max_positions=args.max_positions,
        position_size=args.position_size,
        holding_days=int(exit_variant["holding_days"]),
    )


def _row(entry, exit_name, signal_count, label, start, end, result) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    reasons = _exit_reasons(result.trades)
    return {
        "entry_variant": entry,
        "exit_variant": exit_name,
        "window": label,
        "start": start,
        "end": end,
        "signals_all_windows": signal_count,
        "total_return": metrics["total_return"],
        "annualized_return": metrics["annualized_return"],
        "max_drawdown": metrics["max_drawdown"],
        "sharpe_ratio": metrics["sharpe_ratio"],
        "total_trades": metrics["total_trades"],
        "win_rate": metrics["win_rate"],
        "profit_factor": metrics["profit_factor"],
        "avg_holding_days": metrics["avg_holding_days"],
        "exit_reasons": json.dumps(reasons, ensure_ascii=False),
    }


def _exit_reasons(trades) -> dict[str, int]:
    out: dict[str, int] = {}
    for trade in trades:
        key = trade.reason_key or trade.exit_reason or "unknown"
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items(), key=lambda item: (-item[1], item[0])))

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
        "entry_variants": ENTRY_VARIANTS,
        "exit_variants": EXIT_VARIANTS,
        "rows": rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", rows)

def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# Big Bullish Entry/Exit Matrix", "", "| entry | exit | windows | ret | dd | sharpe | trades |"]
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: |")
    for row in _aggregate(rows):
        lines.append(
            f"| {row['entry_variant']} | {row['exit_variant']} | {row['windows']} | "
            f"{row['avg_return']:.2%} | {row['worst_drawdown']:.2%} | "
            f"{row['avg_sharpe']:.2f} | {row['trades']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["entry_variant"], row["exit_variant"]), []).append(row)
    out = []
    for (entry, exit_name), items in grouped.items():
        out.append({
            "entry_variant": entry, "exit_variant": exit_name, "windows": len(items),
            "avg_return": sum(float(i["total_return"]) for i in items) / len(items),
            "worst_drawdown": max(float(i["max_drawdown"]) for i in items),
            "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items),
            "trades": sum(int(i["total_trades"]) for i in items),
        })
    return sorted(out, key=lambda item: (item["avg_sharpe"], item["avg_return"]), reverse=True)

if __name__ == "__main__":
    raise SystemExit(main())
