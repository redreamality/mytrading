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
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import BigBullishStrategy, get_strategy
from mytrading.strategies.signal_overlay import SignalOverlayStrategy


WINDOWS = (
    ("2020", "2020-01-01", "2020-12-31"),
    ("2021", "2021-01-01", "2021-12-31"),
    ("2022", "2022-01-01", "2022-12-31"),
    ("2023", "2023-01-01", "2023-12-31"),
    ("2024", "2024-01-01", "2024-12-31"),
)
DEFAULT_BASES = "bbi_kdj_line_lifecycle,zhixing_b2_key_k,bbi_short_long"
OVERLAY_VARIANTS = (
    {"label": "signal_close_lb0", "lookback": 0, "params": {"entry_confirm_days": 0}},
    {"label": "signal_close_lb3", "lookback": 3, "params": {"entry_confirm_days": 0}},
    {"label": "hold_low_2d_lb0", "lookback": 0, "params": {"entry_confirm_days": 2, "entry_low_buffer": 0.98}},
    {"label": "hold_low_2d_lb3", "lookback": 3, "params": {"entry_confirm_days": 2, "entry_low_buffer": 0.98}},
    {
        "label": "hold_low_3d_reclaim_lb3",
        "lookback": 3,
        "params": {"entry_confirm_days": 3, "entry_low_buffer": 0.98, "entry_require_reclaim_close": True},
    },
)

def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(
        MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=(args.limit or None),
    ))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    overlay_tables = _overlay_tables(data, all_days)
    rows: list[dict[str, Any]] = []
    for base_name in _names(args.bases):
        rows.extend(_run_base(base_name, data, all_days, overlay_tables, args))
        _write_outputs(out_dir, rows, args)
    _write_outputs(out_dir, rows, args)
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run base strategies with big_bullish overlay variants.")
    parser.add_argument("--bases", default=DEFAULT_BASES)
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_overlay_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--position-size", type=float, default=0.2)
    return parser.parse_args()

def _names(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _overlay_tables(data, all_days) -> dict[str, tuple[BigBullishStrategy, dict[date, list[str]], int]]:
    out = {}
    for spec in OVERLAY_VARIANTS:
        strategy = BigBullishStrategy(**spec["params"])
        signal_index = build_signal_index(strategy, data, all_days) or {}
        out[spec["label"]] = (strategy, signal_index, sum(len(codes) for codes in signal_index.values()))
        logging.info("overlay %s signals=%s", spec["label"], out[spec["label"]][2])
    return out


def _run_base(base_name, data, all_days, overlay_tables, args) -> list[dict[str, Any]]:
    params = load_strategies_config().get(base_name, {}).get("params", {})
    base = get_strategy(base_name, **params)
    base_index = build_signal_index(base, data, all_days) or {}
    base_count = sum(len(codes) for codes in base_index.values())
    rows = _run_variant(base_name, "baseline", base, base_index, base_count, None, data, all_days, args)
    for spec in OVERLAY_VARIANTS:
        overlay, overlay_index, overlay_count = overlay_tables[spec["label"]]
        filtered = _filter_recent(base_index, overlay_index, all_days, int(spec["lookback"]))
        strategy = SignalOverlayStrategy(base, [overlay], lookback_days=int(spec["lookback"]))
        used = sum(len(codes) for codes in filtered.values())
        rows.extend(_run_variant(base_name, spec["label"], strategy, filtered, used, overlay_count, data, all_days, args))
    return rows

def _run_variant(base, overlay, strategy, signal_index, used_count, overlay_count, data, all_days, args):
    rows = []
    for label, start, end in WINDOWS:
        result = BacktestEngine(_config(args)).run(
            strategy, data, start, end, trading_days=all_days, signal_index=signal_index,
        )
        row = _row(base, overlay, used_count, overlay_count, label, start, end, result)
        rows.append(row)
        logging.info("%s/%s %s ret=%.2f%% trades=%s", base, overlay, label, row["total_return"] * 100, row["total_trades"])
    return rows


def _filter_recent(base_index, overlay_index, all_days: list[date], lookback: int) -> dict[date, list[str]]:
    order = {day: i for i, day in enumerate(all_days)}
    overlay_by_code: dict[str, set[date]] = {}
    for day, codes in overlay_index.items():
        for code in codes:
            overlay_by_code.setdefault(code, set()).add(day)
    out: dict[date, list[str]] = {}
    for day, codes in base_index.items():
        base_i = order.get(day)
        if base_i is None:
            continue
        matched = [code for code in codes if _confirmed_recently(overlay_by_code.get(code, set()), base_i, order, lookback)]
        if matched:
            out[day] = matched
    return out


def _confirmed_recently(days: set[date], base_i: int, order: dict[date, int], lookback: int) -> bool:
    return any(day in order and 0 <= base_i - order[day] <= lookback for day in days)


def _config(args) -> BacktestConfig:
    return BacktestConfig(
        initial_capital=args.initial_capital,
        max_positions=args.max_positions,
        position_size=args.position_size,
    )


def _row(base, overlay, used_count, overlay_count, label, start, end, result) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    return {
        "base": base, "overlay": overlay, "window": label, "start": start, "end": end,
        "signals": used_count, "overlay_signals": overlay_count or "",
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
    payload = {"generated_at": datetime.now().isoformat(), "adjust": args.adjust, "windows": WINDOWS, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", rows)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# Big Bullish Overlay Matrix", "", "| base | overlay | active | ret | delta | dd | sharpe | trades |"]
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in _aggregate(rows):
        delta = "n/a" if row["inactive"] else f"{row['delta_return']:.2%}"
        lines.append(
            f"| {row['base']} | {row['overlay']} | {row['active_windows']}/5 | {row['avg_return']:.2%} | "
            f"{delta} | {row['worst_drawdown']:.2%} | {row['avg_sharpe']:.2f} | {row['trades']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
def _aggregate(rows):
    baseline = {(r["base"], r["window"]): float(r["total_return"]) for r in rows if r["overlay"] == "baseline"}
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["base"], row["overlay"]), []).append(row)
    out = []
    for (base, overlay), items in grouped.items():
        avg_ret = sum(float(i["total_return"]) for i in items) / len(items)
        base_ret = sum(baseline.get((base, i["window"]), 0.0) for i in items) / len(items)
        trades = sum(int(i["total_trades"]) for i in items)
        out.append({
            "base": base, "overlay": overlay, "avg_return": avg_ret,
            "delta_return": avg_ret - base_ret,
            "worst_drawdown": max(float(i["max_drawdown"]) for i in items),
            "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items),
            "trades": trades,
            "active_windows": sum(int(i["total_trades"]) > 0 for i in items),
            "inactive": trades == 0 and overlay != "baseline",
        })
    return sorted(out, key=lambda item: (item["base"], item["inactive"], -item["delta_return"]))
if __name__ == "__main__":
    raise SystemExit(main())
