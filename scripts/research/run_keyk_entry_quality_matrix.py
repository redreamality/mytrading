from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, date
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_keyk_big_bullish_feature_matrix as feature_matrix
import run_keyk_big_bullish_sleeve_walkforward as walkforward

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, filter_by_date, normalize_input_dates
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
    key_indexes, score_rows = _score_filtered_indexes(
        raw_key_index, key_strategy, data, args.key_congestion_max, args.key_score_mins,
    )
    big_strategy, big_config, big_index = walkforward._big_bullish_defensive(data, all_days, args)
    rows, curves, legs = _run(windows, data, all_days, key_strategy, key_indexes, big_strategy, big_index, big_config, args, out_dir)
    _write_outputs(out_dir, rows, curves, legs, score_rows, args, windows)
    print(json.dumps({"out_dir": str(out_dir), "windows": len(windows), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Matrix key_k entry score filters under congestion guard.")
    parser.add_argument("--output", default="artifacts/backtest/keyk_entry_quality_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--start", default="2020-01-01")
    parser.add_argument("--end", default="2026-05-08")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--sleeve-weight", type=float, default=0.30)
    parser.add_argument("--key-congestion-max", type=int, default=3)
    parser.add_argument("--key-score-mins", default="all,21,27,31,36")
    parser.add_argument("--key-stop", type=float, default=0.05)
    parser.add_argument("--key-holding-days", type=int, default=5)
    parser.add_argument("--window-labels", default="")
    parser.add_argument("--window-offset", type=int, default=0)
    parser.add_argument("--stop-after-windows", type=int, default=0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


def _score_filtered_indexes(raw_index, strategy, data, max_day_count: int, raw_mins: str):
    scored: dict[date, list[tuple[float, str]]] = {}
    score_rows: list[dict[str, Any]] = []
    for day, codes in raw_index.items():
        day_scores = []
        if len(codes) <= max_day_count:
            for code in codes:
                score = _score(strategy, data, day, code)
                if score is None:
                    continue
                day_scores.append((score, code))
                score_rows.append({"date": day.isoformat(), "code": code, "score": score, "raw_count": len(codes)})
        scored[day] = sorted(day_scores, reverse=True)
    indexes = {}
    for label, threshold in _thresholds(raw_mins):
        name = f"key_score_{label}"
        indexes[name] = {
            day: [code for score, code in items if threshold is None or score >= threshold]
            for day, items in scored.items()
        }
    return indexes, score_rows


def _score(strategy, data, day: date, code: str) -> float | None:
    if code not in data:
        return None
    hist = filter_by_date(data[code], day, "le")
    if hist.empty:
        return None
    try:
        return float(strategy.get_signal_score(hist))
    except Exception:
        return None


def _thresholds(raw: str) -> list[tuple[str, float | None]]:
    out = []
    for item in [value.strip() for value in raw.split(",") if value.strip()]:
        out.append(("all", None) if item == "all" else (item.replace(".", "p"), float(item)))
    return out


def _run(windows, data, all_days, key_strategy, key_indexes, big_strategy, big_index, big_config, args, out_dir):
    rows: list[dict[str, Any]] = []
    curves: list[dict[str, Any]] = []
    legs: list[dict[str, Any]] = []
    key_config = BacktestConfig(
        initial_capital=args.initial_capital,
        max_positions=5,
        position_size=0.2,
        holding_days=args.key_holding_days,
        stop_loss=args.key_stop,
    )
    for label, start, end in windows:
        big = BacktestEngine(big_config).run(big_strategy, data, start, end, trading_days=all_days, signal_index=big_index)
        big_curve = walkforward._norm_curve(big, args.initial_capital)
        legs.append(_leg_row("big", "big_no_stop", label, start, end, big))
        for name, key_index in key_indexes.items():
            key = BacktestEngine(key_config).run(key_strategy, data, start, end, trading_days=all_days, signal_index=key_index)
            spec = f"{name}_stop{int(args.key_stop * 100)}__big_no_stop"
            points, series = walkforward._blend_curves(
                walkforward._norm_curve(key, args.initial_capital), big_curve, args.sleeve_weight,
            )
            rows.append(_combo_row(spec, label, start, end, series, key, big))
            curves.extend(feature_matrix._curve_rows(spec, label, points, series))
            legs.append(_leg_row("key", name, label, start, end, key))
        logging.info("%s rows=%s", label, len(rows))
        _write_outputs(out_dir, rows, curves, legs, [], args, windows)
    return rows, curves, legs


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
    m = result.metrics
    return {
        "family": family, "variant": variant, "window": label, "start": start, "end": end,
        "total_return": m.total_return, "profit_factor": m.profit_factor,
        "win_rate": m.win_rate, "max_drawdown": m.max_drawdown,
        "total_trades": m.total_trades, "avg_return_per_trade": m.avg_return_per_trade,
        "avg_holding_days": m.avg_holding_days,
    }


def _write_outputs(out_dir: Path, rows, curves, legs, scores, args, windows) -> None:
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "equity_curves.csv", curves)
    feature_matrix._write_csv(out_dir / "legs.csv", legs)
    if scores:
        feature_matrix._write_csv(out_dir / "scores.csv", scores)
    aggregates = feature_matrix._aggregate(rows)
    payload = {
        "generated_at": datetime.now().isoformat(), "args": vars(args),
        "windows": windows, "aggregates": aggregates, "rows": rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    feature_matrix._write_readme(out_dir / "README.md", aggregates)


if __name__ == "__main__":
    raise SystemExit(main())
