from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from dataclasses import asdict, replace
from datetime import datetime, date
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_keyk_big_bullish_sleeve_walkforward as walkforward

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates, rank_picks_by_score
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    windows = _select_windows(walkforward._rolling_windows(args.start, args.end, args.months), args)
    data = normalize_input_dates(load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=(args.limit or None)))
    all_days = collect_trading_days(data, parse_date(args.start), parse_date(args.end))
    key_strategy = walkforward._key_strategy()
    big_strategy, big_config, big_index = walkforward._big_bullish_defensive(data, all_days, args)
    key_index = build_signal_index(key_strategy, data, all_days) or {}
    rows, curves, legs = _run_matrix(windows, data, all_days, key_strategy, key_index, big_strategy, big_index, big_config, args, out_dir)
    _write_outputs(out_dir, rows, curves, legs, args, windows)
    print(json.dumps({"out_dir": str(out_dir), "windows": len(windows), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test key_k daily caps and big_bullish disaster stops.")
    parser.add_argument("--output", default="artifacts/backtest/keyk_big_bullish_feature_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--start", default="2020-01-01")
    parser.add_argument("--end", default="2026-05-08")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--sleeve-weight", type=float, default=0.30)
    parser.add_argument("--key-caps", default="all,3,5")
    parser.add_argument("--key-congestion-maxes", default="all")
    parser.add_argument("--big-stops", default="none,0.08,0.10,0.12")
    parser.add_argument("--window-labels", default="")
    parser.add_argument("--window-offset", type=int, default=0)
    parser.add_argument("--stop-after-windows", type=int, default=0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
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


def _run_matrix(windows, data, all_days, key_strategy, key_index, big_strategy, big_index, big_config, args, out_dir: Path | None = None):
    key_specs = _key_specs(args.key_caps, args.key_congestion_maxes)
    big_specs = _big_specs(args.big_stops)
    rows: list[dict[str, Any]] = []
    curves: list[dict[str, Any]] = []
    legs: list[dict[str, Any]] = []
    key_indexes = _build_key_indexes(key_index, key_specs, key_strategy, data)
    key_config = BacktestConfig(initial_capital=args.initial_capital, max_positions=5, position_size=0.2, holding_days=5)
    for label, start, end in windows:
        key_runs = {name: BacktestEngine(key_config).run(key_strategy, data, start, end, trading_days=all_days, signal_index=idx) for name, idx in key_indexes.items()}
        big_runs = {name: BacktestEngine(replace(big_config, stop_loss=stop)).run(big_strategy, data, start, end, trading_days=all_days, signal_index=big_index) for name, stop in big_specs}
        legs.extend(_leg_rows(label, start, end, key_runs, big_runs))
        for key_name, key_result in key_runs.items():
            for big_name, big_result in big_runs.items():
                spec = f"{key_name}__{big_name}"
                points, series = walkforward._blend_curves(walkforward._norm_curve(key_result, args.initial_capital), walkforward._norm_curve(big_result, args.initial_capital), args.sleeve_weight)
                rows.append(_combo_row(spec, label, start, end, series, key_result, big_result))
                curves.extend(_curve_rows(spec, label, points, series))
        logging.info("%s rows=%s", label, len(rows))
        if out_dir:
            _write_outputs(out_dir, rows, curves, legs, args, windows)
    return rows, curves, legs


def _key_specs(raw_caps: str, raw_max_days: str) -> list[tuple[str, int | None, int | None]]:
    out = []
    for cap_item in _items(raw_caps):
        cap = None if cap_item == "all" else int(cap_item)
        base = "key_all" if cap is None else f"key_cap{cap}"
        for max_item in _items(raw_max_days):
            max_day = None if max_item == "all" else int(max_item)
            suffix = "" if max_day is None else f"_maxday{max_day}"
            out.append((f"{base}{suffix}", cap, max_day))
    return out


def _big_specs(raw: str) -> list[tuple[str, float | None]]:
    out = []
    for item in _items(raw):
        stop = None if item == "none" else float(item)
        out.append(("big_no_stop" if stop is None else f"big_stop{int(stop * 100)}", stop))
    return out


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _build_key_indexes(index: dict[date, list[str]], specs, strategy, data) -> dict[str, dict[date, list[str]]]:
    ranked = {day: rank_picks_by_score(codes, data, day, strategy) for day, codes in index.items()}
    return {name: _cap_ranked_index(ranked, index, cap, max_day) for name, cap, max_day in specs}


def _cap_ranked_index(ranked, raw, cap: int | None, max_day_count: int | None) -> dict[date, list[str]]:
    out = {}
    for day, codes in ranked.items():
        if max_day_count is not None and len(raw.get(day, [])) > max_day_count:
            out[day] = []
        else:
            out[day] = list(codes) if cap is None else list(codes[:cap])
    return out


def _cap_index(index: dict[date, list[str]], cap: int | None, max_day_count: int | None, strategy, data) -> dict[date, list[str]]:
    return _build_key_indexes(index, [("tmp", cap, max_day_count)], strategy, data)["tmp"]


def _combo_row(spec: str, label: str, start: str, end: str, series: np.ndarray, key, big) -> dict[str, Any]:
    return {
        "variant": spec, "window": label, "start": start, "end": end,
        "total_return": float(series[-1] - 1.0), "max_drawdown": walkforward._max_drawdown(series),
        "sharpe_ratio": walkforward._sharpe(series), "key_return": key.metrics.total_return,
        "big_return": big.metrics.total_return, "key_trades": key.metrics.total_trades,
        "big_trades": big.metrics.total_trades, "total_trades": key.metrics.total_trades + big.metrics.total_trades,
    }


def _leg_rows(label: str, start: str, end: str, key_runs, big_runs) -> list[dict[str, Any]]:
    rows = []
    for family, runs in (("key", key_runs), ("big", big_runs)):
        for name, result in runs.items():
            metrics = asdict(result.metrics)
            rows.append({"family": family, "variant": name, "window": label, "start": start, "end": end, **metrics})
    return rows


def _curve_rows(spec: str, label: str, points, series: np.ndarray) -> list[dict[str, Any]]:
    peak = np.maximum.accumulate(series)
    return [{"variant": spec, "window": label, "date": point["date"], "point": point["point"], "equity_norm": float(equity), "drawdown": float(dd)} for point, equity, dd in zip(points, series, (peak - series) / peak)]


def _write_outputs(out_dir: Path, rows, curves, legs, args, windows) -> None:
    _write_csv(out_dir / "summary.csv", rows)
    _write_csv(out_dir / "equity_curves.csv", curves)
    _write_csv(out_dir / "legs.csv", legs)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "windows": windows, "aggregates": _aggregate(rows), "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", payload["aggregates"])


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for variant in sorted({row["variant"] for row in rows}):
        items = [row for row in rows if row["variant"] == variant]
        returns = [float(item["total_return"]) for item in items]
        positives = [value for value in returns if value > 0]
        negatives = [value for value in returns if value < 0]
        gross_loss = abs(sum(negatives))
        avg_loss = abs(sum(negatives) / len(negatives)) if negatives else 0.0
        avg_gain = sum(positives) / len(positives) if positives else 0.0
        out.append({
            "variant": variant, "positive_windows": len(positives), "windows": len(items),
            "window_profit_factor": sum(positives) / gross_loss if gross_loss else 999.0,
            "payoff_ratio": avg_gain / avg_loss if avg_loss else 999.0,
            "avg_gain": avg_gain, "avg_loss": avg_loss,
            "avg_return": sum(returns) / len(returns), "worst_return": min(returns),
            "worst_drawdown": max(float(i["max_drawdown"]) for i in items),
            "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items),
            "trades": sum(int(i["total_trades"]) for i in items),
        })
    return sorted(out, key=lambda row: (row["window_profit_factor"], row["payoff_ratio"], row["avg_return"]), reverse=True)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# KeyK Big Bullish Feature Matrix", "", "| variant | pf | payoff | ret | worst | dd | win+ | trades |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(f"| {row['variant']} | {row['window_profit_factor']:.2f} | {row['payoff_ratio']:.2f} | {row['avg_return']:.2%} | {row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | {row['positive_windows']}/{row['windows']} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
