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

WINDOWS = (
    ("2020", "2020-01-01", "2020-12-31"),
    ("2021", "2021-01-01", "2021-12-31"),
    ("2022", "2022-01-01", "2022-12-31"),
    ("2023", "2023-01-01", "2023-12-31"),
    ("2024", "2024-01-01", "2024-12-31"),
)
DEFAULT_BASES = "bbi_kdj_line_lifecycle,zhixing_b2_key_k,bbi_short_long"
CONFIRM_VARIANTS = (
    {"label": "signal_close", "params": {"entry_confirm_days": 0}},
    {"label": "hold_low_2d", "params": {"entry_confirm_days": 2, "entry_low_buffer": 0.98}},
    {
        "label": "hold_low_3d_reclaim",
        "params": {"entry_confirm_days": 3, "entry_low_buffer": 0.98, "entry_require_reclaim_close": True},
    },
)
WAIT_DAYS = (3, 5, 10, 20)

class WatchlistConfirmStrategy:
    def __init__(self, base, confirm: BigBullishStrategy, label: str, wait_days: int) -> None:
        self.base = base
        self.confirm = confirm
        self.label = label
        self.wait_days = wait_days
        self.name = f"{base.name}_watch_{label}_{wait_days}d"
        self.description = f"{base.description} -> wait {label}"

    def __getattr__(self, name: str):
        return getattr(self.base, name)
    def get_entry_context(self, hist):
        context = self.base.get_entry_context(hist)
        context["watchlist_confirm"] = self.label
        context["watchlist_wait_days"] = self.wait_days
        return context
    def get_factor_hits(self, hist) -> list[str]:
        return list(self.base.get_factor_hits(hist)) + [f"FUTURE_CONFIRMED_BY_{self.label.upper()}"]

def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=(args.limit or None)))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    confirm_tables = _confirm_tables(data, all_days)
    rows: list[dict[str, Any]] = []
    for base_name in _names(args.bases):
        rows.extend(_run_base(base_name, data, all_days, confirm_tables, args))
        _write_outputs(out_dir, rows, args)
    _write_outputs(out_dir, rows, args)
    return 0

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run future big_bullish confirmation after base watchlist signals.")
    parser.add_argument("--bases", default=DEFAULT_BASES)
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_watchlist_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--position-size", type=float, default=0.2)
    return parser.parse_args()

def _names(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _confirm_tables(data, all_days):
    out = {}
    for spec in CONFIRM_VARIANTS:
        strategy = BigBullishStrategy(**spec["params"])
        index = build_signal_index(strategy, data, all_days) or {}
        out[spec["label"]] = (strategy, index, sum(len(codes) for codes in index.values()))
        logging.info("confirm %s signals=%s", spec["label"], out[spec["label"]][2])
    return out

def _run_base(base_name, data, all_days, confirm_tables, args):
    params = load_strategies_config().get(base_name, {}).get("params", {})
    base = get_strategy(base_name, **params)
    base_index = build_signal_index(base, data, all_days) or {}
    base_count = sum(len(codes) for codes in base_index.values())
    rows = _run_variant(base_name, "baseline", base, base_index, base_count, "", data, all_days, args)
    for label, (confirm, confirm_index, confirm_count) in confirm_tables.items():
        for wait_days in WAIT_DAYS:
            signal_index = _future_confirmed(base_index, confirm_index, all_days, wait_days)
            name = f"{label}_next{wait_days}d"
            strategy = WatchlistConfirmStrategy(base, confirm, label, wait_days)
            used = sum(len(codes) for codes in signal_index.values())
            rows.extend(_run_variant(base_name, name, strategy, signal_index, used, confirm_count, data, all_days, args))
    return rows

def _future_confirmed(base_index, confirm_index, all_days: list[date], wait_days: int) -> dict[date, list[str]]:
    order = {day: i for i, day in enumerate(all_days)}
    base_by_code: dict[str, set[int]] = {}
    for day, codes in base_index.items():
        if day not in order:
            continue
        for code in codes:
            base_by_code.setdefault(code, set()).add(order[day])
    out: dict[date, list[str]] = {}
    for confirm_day, codes in confirm_index.items():
        confirm_i = order.get(confirm_day)
        if confirm_i is None:
            continue
        matched = [code for code in codes if _has_prior_base(base_by_code.get(code, set()), confirm_i, wait_days)]
        if matched:
            out[confirm_day] = matched
    return out

def _has_prior_base(base_indexes: set[int], confirm_i: int, wait_days: int) -> bool:
    return any(1 <= confirm_i - base_i <= wait_days for base_i in base_indexes)

def _run_variant(base, variant, strategy, signal_index, signal_count, confirm_count, data, all_days, args):
    if signal_count == 0 and variant != "baseline":
        return [_empty_row(base, variant, confirm_count, label, start, end) for label, start, end in WINDOWS]
    rows = []
    for label, start, end in WINDOWS:
        result = BacktestEngine(_config(args)).run(strategy, data, start, end, trading_days=all_days, signal_index=signal_index)
        rows.append(_row(base, variant, signal_count, confirm_count, label, start, end, result))
        logging.info("%s/%s %s ret=%.2f%% trades=%s", base, variant, label, rows[-1]["total_return"] * 100, rows[-1]["total_trades"])
    return rows

def _config(args) -> BacktestConfig:
    return BacktestConfig(initial_capital=args.initial_capital, max_positions=args.max_positions, position_size=args.position_size)

def _empty_row(base, variant, confirm_count, label, start, end):
    return {"base": base, "variant": variant, "window": label, "start": start, "end": end, "signals": 0, "confirm_signals": confirm_count, "total_return": 0.0, "annualized_return": 0.0, "max_drawdown": 0.0, "sharpe_ratio": 0.0, "total_trades": 0, "win_rate": 0.0, "profit_factor": 0.0, "avg_holding_days": 0.0}

def _row(base, variant, signal_count, confirm_count, label, start, end, result):
    metrics = asdict(result.metrics)
    return {
        "base": base, "variant": variant, "window": label, "start": start, "end": end,
        "signals": signal_count, "confirm_signals": confirm_count,
        "total_return": metrics["total_return"], "annualized_return": metrics["annualized_return"],
        "max_drawdown": metrics["max_drawdown"], "sharpe_ratio": metrics["sharpe_ratio"],
        "total_trades": metrics["total_trades"], "win_rate": metrics["win_rate"],
        "profit_factor": metrics["profit_factor"], "avg_holding_days": metrics["avg_holding_days"],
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
    lines = ["# Big Bullish Watchlist Matrix", "", "| base | variant | active | ret | delta | dd | sharpe | trades |"]
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in _aggregate(rows):
        delta = "n/a" if row["inactive"] else f"{row['delta_return']:.2%}"
        lines.append(f"| {row['base']} | {row['variant']} | {row['active_windows']}/5 | {row['avg_return']:.2%} | {delta} | {row['worst_drawdown']:.2%} | {row['avg_sharpe']:.2f} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

def _aggregate(rows):
    baseline = {(r["base"], r["window"]): float(r["total_return"]) for r in rows if r["variant"] == "baseline"}
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["base"], row["variant"]), []).append(row)
    out = []
    for (base, variant), items in grouped.items():
        avg_ret = sum(float(i["total_return"]) for i in items) / len(items)
        base_ret = sum(baseline.get((base, i["window"]), 0.0) for i in items) / len(items)
        trades = sum(int(i["total_trades"]) for i in items)
        out.append({
            "base": base, "variant": variant, "avg_return": avg_ret, "delta_return": avg_ret - base_ret,
            "worst_drawdown": max(float(i["max_drawdown"]) for i in items),
            "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items),
            "trades": trades, "active_windows": sum(int(i["total_trades"]) > 0 for i in items),
            "inactive": trades == 0 and variant != "baseline",
        })
    return sorted(out, key=lambda item: (item["base"], item["inactive"], -item["delta_return"]))

if __name__ == "__main__":
    raise SystemExit(main())
