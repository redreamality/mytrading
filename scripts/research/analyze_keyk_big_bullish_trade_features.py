from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_keyk_big_bullish_sleeve_walkforward as walkforward

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=(args.limit or None)))
    windows = _select_windows(walkforward._rolling_windows(args.start, args.end, args.months), args)
    all_days = collect_trading_days(data, parse_date(args.start), parse_date(args.end))
    key_strategy = walkforward._key_strategy()
    big_strategy, big_config, big_signal_index = walkforward._big_bullish_defensive(data, all_days, args)
    key_signal_index = build_signal_index(key_strategy, data, all_days)
    rows = _run_windows(windows, data, all_days, key_strategy, key_signal_index, big_strategy, big_signal_index, big_config, args, out_dir)
    _write_outputs(out_dir, rows, args)
    print(json.dumps({"out_dir": str(out_dir), "windows": len(windows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose trade features for key_k plus big_bullish sleeve.")
    parser.add_argument("--output", default="artifacts/backtest/keyk_big_bullish_trade_features")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--start", default="2020-01-01")
    parser.add_argument("--end", default="2026-05-08")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--sleeve-weight", type=float, default=0.30)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--window-labels", default="", help="Comma-separated labels such as 202001_202006.")
    parser.add_argument("--window-offset", type=int, default=0)
    parser.add_argument("--stop-after-windows", type=int, default=0)
    parser.add_argument("--no-flush-each-window", action="store_true")
    return parser.parse_args()


def _select_windows(windows, args) -> list[tuple[str, str, str]]:
    if args.window_labels:
        labels = {item.strip() for item in args.window_labels.split(",") if item.strip()}
        windows = [item for item in windows if item[0] in labels]
    if args.window_offset:
        windows = windows[int(args.window_offset):]
    if args.stop_after_windows:
        windows = windows[: int(args.stop_after_windows)]
    return windows


def _run_windows(windows, data, all_days, key_strategy, key_index, big_strategy, big_index, big_config, args, out_dir: Path | None = None) -> dict[str, list[dict[str, Any]]]:
    key_config = BacktestConfig(initial_capital=args.initial_capital, max_positions=5, position_size=0.2, holding_days=5)
    trades: list[dict[str, Any]] = []
    windows_out: list[dict[str, Any]] = []
    contributions: list[dict[str, Any]] = []
    for label, start, end in windows:
        key = BacktestEngine(key_config).run(key_strategy, data, start, end, trading_days=all_days, signal_index=key_index)
        big = BacktestEngine(big_config).run(big_strategy, data, start, end, trading_days=all_days, signal_index=big_index)
        key_rows = _trade_rows(label, start, end, "key_k", key.trades)
        big_rows = _trade_rows(label, start, end, "big_bullish_defensive", big.trades)
        trades.extend(key_rows + big_rows)
        windows_out.append(_window_row(label, start, end, "key_k", key, key_rows, key_index))
        windows_out.append(_window_row(label, start, end, "big_bullish_defensive", big, big_rows, big_index))
        contributions.append(_contribution_row(label, start, end, key, big, args.sleeve_weight))
        if out_dir and not args.no_flush_each_window:
            _write_outputs(out_dir, _rows(trades, windows_out, contributions), args)
        logging.info("%s key=%.2f%% big=%.2f%%", label, key.metrics.total_return * 100, big.metrics.total_return * 100)
    return _rows(trades, windows_out, contributions)


def _rows(trades, windows_out, contributions) -> dict[str, list[dict[str, Any]]]:
    return {"trades": trades, "window_features": windows_out, "window_contributions": contributions, "exit_reason_features": _exit_reason_rows(trades)}


def _trade_rows(label: str, start: str, end: str, strategy: str, trades) -> list[dict[str, Any]]:
    out = []
    for trade in trades:
        row = trade.to_dict()
        reason_key = row.get("reason_key") or ("unclassified_exit" if row.get("exit_reason") else "")
        decision_layer = row.get("decision_layer") or ("backtest" if reason_key == "unclassified_exit" else "")
        out.append({
            "window": label, "start": start, "end": end, "strategy": strategy,
            "code": row["code"], "buy_signal_date": row.get("buy_signal_date"),
            "buy_date": row["buy_date"], "sell_date": row["sell_date"],
            "return": row["return"], "holding_days": row["holding_days"],
            "shares": row["shares"], "reason_key": reason_key,
            "decision_layer": decision_layer,
            "signal_family": row.get("signal_family") or "",
            "exit_reason": row.get("exit_reason") or "",
            "factor_hits": "|".join(row.get("factor_hits") or []),
            "buy_value": float(row["buy_price"]) * int(row["shares"]),
            "pnl_value": (float(row["sell_price"]) - float(row["buy_price"])) * int(row["shares"]),
        })
    return out


def _window_row(label: str, start: str, end: str, strategy: str, result, trades: list[dict[str, Any]], signal_index) -> dict[str, Any]:
    returns = [float(row["return"]) for row in trades]
    stats = _signal_stats(signal_index, start, end)
    metrics = asdict(result.metrics)
    return {
        "window": label, "start": start, "end": end, "strategy": strategy,
        "total_return": metrics["total_return"], "max_drawdown": metrics["max_drawdown"],
        "sharpe_ratio": metrics["sharpe_ratio"], "total_trades": metrics["total_trades"],
        "win_rate": metrics["win_rate"], "avg_return_per_trade": metrics["avg_return_per_trade"],
        "median_trade_return": median(returns) if returns else 0.0,
        "loss_trade_rate": _rate([value < 0 for value in returns]),
        "avg_holding_days": metrics["avg_holding_days"], **stats,
    }


def _contribution_row(label: str, start: str, end: str, key, big, sleeve_weight: float) -> dict[str, Any]:
    key_return = float(key.metrics.total_return)
    big_return = float(big.metrics.total_return)
    combo = key_return * (1.0 - sleeve_weight) + big_return * sleeve_weight
    return {
        "window": label, "start": start, "end": end, "combo_return": combo,
        "key_return": key_return, "big_bullish_return": big_return,
        "key_trades": key.metrics.total_trades, "big_bullish_trades": big.metrics.total_trades,
        "failure_bucket": _failure_bucket(key_return, big_return, combo),
    }


def _exit_reason_rows(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in trades:
        key = (row["strategy"], row["reason_key"], row["decision_layer"], row["signal_family"])
        groups[key].append(row)
    out = []
    for (strategy, reason, layer, family), items in groups.items():
        returns = [float(item["return"]) for item in items]
        out.append({
            "strategy": strategy, "reason_key": reason, "decision_layer": layer,
            "signal_family": family, "trades": len(items), "win_rate": _rate([v > 0 for v in returns]),
            "avg_return": mean(returns), "median_return": median(returns),
            "sum_pnl_value": sum(float(item["pnl_value"]) for item in items),
            "avg_holding_days": mean(float(item["holding_days"]) for item in items),
        })
    return sorted(out, key=lambda row: (row["sum_pnl_value"], row["avg_return"]))


def _signal_stats(signal_index, start: str, end: str) -> dict[str, Any]:
    start_ts, end_ts = parse_date(start), parse_date(end)
    counts = [len(items) for day, items in (signal_index or {}).items() if start_ts <= parse_date(str(day)) <= end_ts]
    return {"signal_count": int(sum(counts)), "signal_days": len(counts), "max_signals_per_day": max(counts, default=0)}


def _failure_bucket(key_return: float, big_return: float, combo_return: float) -> str:
    if combo_return >= 0:
        return "combo_positive"
    if key_return < 0 and big_return < 0:
        return "both_negative"
    return "key_drag" if key_return < big_return else "big_bullish_drag"


def _write_outputs(out_dir: Path, rows: dict[str, list[dict[str, Any]]], args) -> None:
    for name, items in rows.items():
        _write_csv(out_dir / f"{name}.csv", items)
    summary = {"generated_at": datetime.now().isoformat(), "args": vars(args), "diagnosis": _diagnosis(rows)}
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", summary)


def _diagnosis(rows: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    contrib = rows["window_contributions"]
    exits = rows["exit_reason_features"][:8]
    combo_returns = [float(row["combo_return"]) for row in contrib]
    buckets = {name: sum(1 for row in contrib if row["failure_bucket"] == name) for name in sorted({row["failure_bucket"] for row in contrib})}
    return {"windows": len(contrib), "positive_combo_windows": sum(v > 0 for v in combo_returns), "avg_combo_return": mean(combo_returns), "worst_combo_return": min(combo_returns), "failure_buckets": buckets, "worst_exit_reasons": exits}


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def _write_readme(path: Path, summary: dict[str, Any]) -> None:
    diag = summary["diagnosis"]
    lines = ["# KeyK Big Bullish Trade Feature Diagnosis", "", f"- combo positive windows: {diag['positive_combo_windows']}/{diag['windows']}", f"- avg/worst combo return: {diag['avg_combo_return']:.2%} / {diag['worst_combo_return']:.2%}", f"- failure buckets: {json.dumps(diag['failure_buckets'], ensure_ascii=False, sort_keys=True)}", "", "## Worst Exit Reasons", "", "| strategy | reason | layer | family | trades | win | avg | pnl |", "| --- | --- | --- | --- | ---: | ---: | ---: | ---: |"]
    for row in diag["worst_exit_reasons"]:
        lines.append(f"| {row['strategy']} | {row['reason_key']} | {row['decision_layer']} | {row['signal_family']} | {row['trades']} | {row['win_rate']:.1%} | {row['avg_return']:.2%} | {row['sum_pnl_value']:.0f} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _rate(mask: list[bool]) -> float:
    return float(sum(mask) / len(mask)) if mask else 0.0


if __name__ == "__main__":
    raise SystemExit(main())
