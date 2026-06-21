from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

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
    key_indexes, entries = _entry_indexes(
        raw_key_index, data, args.key_congestion_max, args.confirm_variants, args.low_buffer,
    )
    big_strategy, big_config, big_index = walkforward._big_bullish_defensive(data, all_days, args)
    rows, curves, legs = _run(windows, data, all_days, key_strategy, key_indexes, big_strategy, big_index, big_config, args, out_dir)
    _write_outputs(out_dir, rows, curves, legs, entries, args, windows)
    print(json.dumps({"out_dir": str(out_dir), "windows": len(windows), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Matrix key_k delayed confirmation entries.")
    parser.add_argument("--output", default="artifacts/backtest/keyk_entry_confirmation_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--start", default="2020-01-01")
    parser.add_argument("--end", default="2026-05-08")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--sleeve-weight", type=float, default=0.30)
    parser.add_argument("--key-congestion-max", type=int, default=3)
    parser.add_argument("--confirm-variants", default="signal,hold1,hold2,reclaim1,reclaim2")
    parser.add_argument("--low-buffer", type=float, default=0.98)
    parser.add_argument("--key-stop", type=float, default=0.05)
    parser.add_argument("--key-holding-days", type=int, default=5)
    parser.add_argument("--window-labels", default="")
    parser.add_argument("--window-offset", type=int, default=0)
    parser.add_argument("--stop-after-windows", type=int, default=0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


def _entry_indexes(raw_index, data, max_day_count: int, raw_variants: str, low_buffer: float):
    variants = _variants(raw_variants)
    by_variant = {name: {} for name in variants}
    entries: list[dict[str, Any]] = []
    for signal_day, codes in raw_index.items():
        if len(codes) > max_day_count:
            continue
        for code in codes:
            for name, spec in variants.items():
                confirm_day = _confirm_day(data.get(code), signal_day, spec, low_buffer)
                if confirm_day is None:
                    continue
                by_variant[name].setdefault(confirm_day, set()).add(code)
                entries.append({"variant": name, "code": code, "signal_date": signal_day.isoformat(), "confirm_date": confirm_day.isoformat()})
    return {name: {day: sorted(codes) for day, codes in index.items()} for name, index in by_variant.items()}, entries


def _variants(raw: str) -> dict[str, dict[str, Any]]:
    out = {}
    for item in [value.strip() for value in raw.split(",") if value.strip()]:
        if item == "signal":
            out["key_entry_signal"] = {"delay": 0}
        elif item.startswith("hold"):
            out[f"key_entry_{item}"] = {"delay": int(item.replace("hold", "")), "hold_low": True}
        elif item.startswith("reclaim"):
            out[f"key_entry_{item}"] = {"delay": int(item.replace("reclaim", "")), "hold_low": True, "reclaim": True}
        else:
            raise ValueError(f"unsupported confirm variant: {item}")
    return out


def _confirm_day(df: pd.DataFrame | None, signal_day: date, spec: dict[str, Any], low_buffer: float) -> date | None:
    if df is None or df.empty:
        return None
    dates = pd.to_datetime(df["date"]).dt.date
    matches = np.flatnonzero(dates == signal_day)
    if len(matches) == 0:
        return None
    idx = int(matches[0])
    delay = int(spec["delay"])
    confirm_idx = idx + delay
    if confirm_idx >= len(df):
        return None
    if delay == 0:
        return signal_day
    signal = df.iloc[idx]
    confirm = df.iloc[idx + 1: confirm_idx + 1]
    if spec.get("hold_low") and float(confirm["low"].min()) < float(signal["low"]) * low_buffer:
        return None
    if spec.get("reclaim") and float(confirm["close"].iloc[-1]) < float(signal["close"]):
        return None
    return pd.Timestamp(df.iloc[confirm_idx]["date"]).date()


def _run(windows, data, all_days, key_strategy, key_indexes, big_strategy, big_index, big_config, args, out_dir):
    rows: list[dict[str, Any]] = []
    curves: list[dict[str, Any]] = []
    legs: list[dict[str, Any]] = []
    key_config = BacktestConfig(initial_capital=args.initial_capital, max_positions=5, position_size=0.2, holding_days=args.key_holding_days, stop_loss=args.key_stop)
    for label, start, end in windows:
        big = BacktestEngine(big_config).run(big_strategy, data, start, end, trading_days=all_days, signal_index=big_index)
        big_curve = walkforward._norm_curve(big, args.initial_capital)
        legs.append(_leg_row("big", "big_no_stop", label, start, end, big))
        for name, key_index in key_indexes.items():
            key = BacktestEngine(key_config).run(key_strategy, data, start, end, trading_days=all_days, signal_index=key_index)
            spec = f"{name}_stop{int(args.key_stop * 100)}__big_no_stop"
            points, series = walkforward._blend_curves(walkforward._norm_curve(key, args.initial_capital), big_curve, args.sleeve_weight)
            rows.append(_combo_row(spec, label, start, end, series, key, big))
            curves.extend(feature_matrix._curve_rows(spec, label, points, series))
            legs.append(_leg_row("key", name, label, start, end, key))
        logging.info("%s rows=%s", label, len(rows))
        _write_outputs(out_dir, rows, curves, legs, [], args, windows)
    return rows, curves, legs


def _combo_row(spec: str, label: str, start: str, end: str, series: np.ndarray, key, big) -> dict[str, Any]:
    return {"variant": spec, "window": label, "start": start, "end": end, "total_return": float(series[-1] - 1.0), "max_drawdown": walkforward._max_drawdown(series), "sharpe_ratio": walkforward._sharpe(series), "key_return": key.metrics.total_return, "big_return": big.metrics.total_return, "key_trades": key.metrics.total_trades, "big_trades": big.metrics.total_trades, "total_trades": key.metrics.total_trades + big.metrics.total_trades}


def _leg_row(family: str, variant: str, label: str, start: str, end: str, result) -> dict[str, Any]:
    m = result.metrics
    return {"family": family, "variant": variant, "window": label, "start": start, "end": end, "total_return": m.total_return, "profit_factor": m.profit_factor, "win_rate": m.win_rate, "max_drawdown": m.max_drawdown, "total_trades": m.total_trades, "avg_return_per_trade": m.avg_return_per_trade, "avg_holding_days": m.avg_holding_days}


def _write_outputs(out_dir: Path, rows, curves, legs, entries, args, windows) -> None:
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "equity_curves.csv", curves)
    feature_matrix._write_csv(out_dir / "legs.csv", legs)
    if entries:
        feature_matrix._write_csv(out_dir / "entries.csv", entries)
    aggregates = feature_matrix._aggregate(rows)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "windows": windows, "aggregates": aggregates, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    feature_matrix._write_readme(out_dir / "README.md", aggregates)


if __name__ == "__main__":
    raise SystemExit(main())
