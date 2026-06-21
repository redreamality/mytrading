from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_keyk_big_bullish_feature_matrix as feature_matrix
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
    windows = feature_matrix._select_windows(
        walkforward._rolling_windows(args.start, args.end, args.months), args,
    )
    data = normalize_input_dates(
        load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=args.limit or None)
    )
    all_days = collect_trading_days(data, parse_date(args.start), parse_date(args.end))
    key_strategy = walkforward._key_strategy()
    raw_key_index = build_signal_index(key_strategy, data, all_days) or {}
    key_index = feature_matrix._cap_index(
        raw_key_index, None, args.key_congestion_max, key_strategy, data,
    )
    big_strategy, big_config, big_index = walkforward._big_bullish_defensive(data, all_days, args)
    rows, curves, legs = _run(windows, data, all_days, key_strategy, key_index, big_strategy, big_index, big_config, args, out_dir)
    _write_outputs(out_dir, rows, curves, legs, args, windows)
    print(json.dumps({"out_dir": str(out_dir), "windows": len(windows), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Matrix key_k exits under the latest congestion guard.")
    parser.add_argument("--output", default="artifacts/backtest/keyk_exit_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--start", default="2020-01-01")
    parser.add_argument("--end", default="2026-05-08")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--sleeve-weight", type=float, default=0.30)
    parser.add_argument("--key-congestion-max", type=int, default=3)
    parser.add_argument("--key-holding-days", default="3,5,8,13")
    parser.add_argument("--key-stops", default="none,0.05,0.08")
    parser.add_argument("--window-labels", default="")
    parser.add_argument("--window-offset", type=int, default=0)
    parser.add_argument("--stop-after-windows", type=int, default=0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


def _run(windows, data, all_days, key_strategy, key_index, big_strategy, big_index, big_config, args, out_dir):
    rows: list[dict[str, Any]] = []
    curves: list[dict[str, Any]] = []
    legs: list[dict[str, Any]] = []
    key_specs = _key_specs(args.key_holding_days, args.key_stops)
    for label, start, end in windows:
        big = BacktestEngine(big_config).run(
            big_strategy, data, start, end, trading_days=all_days, signal_index=big_index,
        )
        legs.append(_leg_row("big", "big_no_stop", label, start, end, big))
        big_curve = walkforward._norm_curve(big, args.initial_capital)
        for name, holding_days, stop_loss in key_specs:
            config = BacktestConfig(
                initial_capital=args.initial_capital,
                max_positions=5,
                position_size=0.2,
                holding_days=holding_days,
                stop_loss=stop_loss,
            )
            key = BacktestEngine(config).run(
                key_strategy, data, start, end, trading_days=all_days, signal_index=key_index,
            )
            spec = f"{name}__big_no_stop"
            points, series = walkforward._blend_curves(
                walkforward._norm_curve(key, args.initial_capital), big_curve, args.sleeve_weight,
            )
            rows.append(_combo_row(spec, label, start, end, series, key, big))
            curves.extend(feature_matrix._curve_rows(spec, label, points, series))
            legs.append(_leg_row("key", name, label, start, end, key))
        logging.info("%s rows=%s", label, len(rows))
        _write_outputs(out_dir, rows, curves, legs, args, windows)
    return rows, curves, legs


def _key_specs(days_raw: str, stops_raw: str) -> list[tuple[str, int, float | None]]:
    specs = []
    for days in _items(days_raw):
        holding_days = int(days)
        for stop in _items(stops_raw):
            stop_loss = None if stop == "none" else float(stop)
            suffix = "nostop" if stop_loss is None else f"stop{int(stop_loss * 100)}"
            specs.append((f"key_h{holding_days}_{suffix}", holding_days, stop_loss))
    return specs


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _combo_row(spec: str, label: str, start: str, end: str, series: np.ndarray, key, big) -> dict[str, Any]:
    return {
        "variant": spec, "window": label, "start": start, "end": end,
        "total_return": float(series[-1] - 1.0),
        "max_drawdown": walkforward._max_drawdown(series),
        "sharpe_ratio": walkforward._sharpe(series),
        "key_return": key.metrics.total_return,
        "big_return": big.metrics.total_return,
        "key_trades": key.metrics.total_trades,
        "big_trades": big.metrics.total_trades,
        "total_trades": key.metrics.total_trades + big.metrics.total_trades,
    }


def _leg_row(family: str, variant: str, label: str, start: str, end: str, result) -> dict[str, Any]:
    metrics = result.metrics
    return {
        "family": family, "variant": variant, "window": label, "start": start, "end": end,
        "total_return": metrics.total_return, "win_rate": metrics.win_rate,
        "profit_factor": metrics.profit_factor, "max_drawdown": metrics.max_drawdown,
        "sharpe_ratio": metrics.sharpe_ratio, "total_trades": metrics.total_trades,
        "avg_return_per_trade": metrics.avg_return_per_trade,
        "avg_holding_days": metrics.avg_holding_days,
    }


def _write_outputs(out_dir: Path, rows, curves, legs, args, windows) -> None:
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "equity_curves.csv", curves)
    feature_matrix._write_csv(out_dir / "legs.csv", legs)
    aggregates = feature_matrix._aggregate(rows)
    payload = {
        "generated_at": datetime.now().isoformat(),
        "args": vars(args),
        "windows": windows,
        "aggregates": aggregates,
        "rows": rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", aggregates)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# KeyK Exit Matrix", "", "| variant | pf | payoff | ret | worst | dd | win+ | trades |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(f"| {row['variant']} | {row['window_profit_factor']:.2f} | {row['payoff_ratio']:.2f} | {row['avg_return']:.2%} | {row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | {row['positive_windows']}/{row['windows']} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
