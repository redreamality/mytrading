from __future__ import annotations

import argparse
import csv
import json
import logging
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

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
COMBOS = (
    {"name": "signal_all_default", "entry": {"entry_confirm_days": 0}, "exit": {"stop": True, "lifecycle": True, "runner": True, "holding_days": 20}},
    {"name": "hold2_no_strategy_stop", "entry": {"entry_confirm_days": 2, "entry_low_buffer": 0.98}, "exit": {"stop": False, "lifecycle": True, "runner": True, "holding_days": 20}},
    {"name": "hold2_time60", "entry": {"entry_confirm_days": 2, "entry_low_buffer": 0.98}, "exit": {"stop": False, "lifecycle": False, "runner": False, "holding_days": 60}},
)
REGIMES = (
    {"name": "none", "rules": ()},
    {"name": "hs300_ma60", "rules": (("sh000300", 60),)},
    {"name": "hs300_ma120", "rules": (("sh000300", 120),)},
    {"name": "zz500_ma60", "rules": (("sh000905", 60),)},
    {"name": "hs300_zz500_ma60", "rules": (("sh000300", 60), ("sh000905", 60))},
)


class BigBullishVariant:
    def __init__(self, base: BigBullishStrategy, exit_spec: dict[str, Any], name: str) -> None:
        self.base = base
        self.exit_spec = exit_spec
        self.name = name
        self.description = f"{base.description} + {name}"

    def __getattr__(self, name: str):
        return getattr(self.base, name)

    def get_stop_loss(self):
        return self.base.get_stop_loss() if self.exit_spec["stop"] else None

    def get_profit_runner(self):
        return self.base.get_profit_runner() if self.exit_spec["runner"] else None

    def get_entry_context(self, hist):
        context = self.base.get_entry_context(hist)
        context["use_zhixing_lifecycle"] = bool(self.exit_spec["lifecycle"])
        return context


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = MarketDataPaths(Path(args.data_root))
    data = normalize_input_dates(load_kline_data(paths, adjust=args.adjust, limit=(args.limit or None)))
    days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    regimes = _regime_dates(paths, days)
    rows: list[dict[str, Any]] = []
    for combo in COMBOS:
        rows.extend(_run_combo(combo, regimes, data, days, args))
        _write_outputs(out_dir, rows, args)
    _write_outputs(out_dir, rows, args)
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run big_bullish market regime filter matrix.")
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_regime_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--position-size", type=float, default=0.2)
    return parser.parse_args()


def _regime_dates(paths: MarketDataPaths, trading_days: list[date]) -> dict[str, set[date]]:
    cache: dict[tuple[str, int], set[date]] = {}
    out = {}
    for regime in REGIMES:
        allowed = set(trading_days)
        for code, window in regime["rules"]:
            key = (code, int(window))
            if key not in cache:
                cache[key] = _above_ma_dates(paths.index_path(code=code), int(window))
            allowed &= cache[key]
        out[regime["name"]] = allowed
    return out


def _above_ma_dates(path: Path, window: int) -> set[date]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    close = pd.to_numeric(df["close"], errors="coerce")
    ma = close.rolling(window, min_periods=max(20, int(window * 0.6))).mean()
    passed = df.loc[close >= ma, "date"].dropna()
    return set(passed.dt.date)


def _run_combo(combo, regimes, data, days, args) -> list[dict[str, Any]]:
    base = BigBullishStrategy(**combo["entry"])
    base_index = build_signal_index(base, data, days) or {}
    strategy = BigBullishVariant(base, combo["exit"], combo["name"])
    rows = []
    for regime_name, allowed in regimes.items():
        signal_index = _filter_index(base_index, allowed)
        signal_count = sum(len(codes) for codes in signal_index.values())
        rows.extend(_run_windows(combo["name"], regime_name, strategy, signal_index, signal_count, data, days, args))
    return rows


def _filter_index(index: dict[date, list[str]], allowed: set[date]) -> dict[date, list[str]]:
    return {day: codes for day, codes in index.items() if day in allowed}


def _run_windows(combo, regime, strategy, signal_index, signal_count, data, days, args):
    rows = []
    for label, start, end in WINDOWS:
        result = BacktestEngine(_config(args, strategy.exit_spec)).run(strategy, data, start, end, trading_days=days, signal_index=signal_index)
        row = _row(combo, regime, signal_count, label, start, end, result)
        rows.append(row)
        logging.info("%s/%s %s ret=%.2f%% dd=%.2f%% trades=%s", combo, regime, label, row["total_return"] * 100, row["max_drawdown"] * 100, row["total_trades"])
    return rows


def _config(args, exit_spec) -> BacktestConfig:
    return BacktestConfig(initial_capital=args.initial_capital, max_positions=args.max_positions, position_size=args.position_size, holding_days=int(exit_spec["holding_days"]))


def _row(combo, regime, signal_count, label, start, end, result):
    metrics = asdict(result.metrics)
    return {
        "combo": combo, "regime": regime, "window": label, "start": start, "end": end, "signals": signal_count,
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
    payload = {"generated_at": datetime.now().isoformat(), "adjust": args.adjust, "regimes": REGIMES, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", rows)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# Big Bullish Regime Matrix", "", "| combo | regime | pos | ret | dd | sharpe | trades |"]
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for row in _aggregate(rows):
        lines.append(f"| {row['combo']} | {row['regime']} | {row['pos_windows']}/5 | {row['avg_return']:.2%} | {row['worst_drawdown']:.2%} | {row['avg_sharpe']:.2f} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _aggregate(rows):
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["combo"], row["regime"]), []).append(row)
    out = []
    for (combo, regime), items in grouped.items():
        out.append({"combo": combo, "regime": regime, "pos_windows": sum(float(i["total_return"]) > 0 for i in items), "avg_return": sum(float(i["total_return"]) for i in items) / len(items), "worst_drawdown": max(float(i["max_drawdown"]) for i in items), "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items), "trades": sum(int(i["total_trades"]) for i in items)})
    return sorted(out, key=lambda item: (item["combo"], -item["avg_sharpe"]))


if __name__ == "__main__":
    raise SystemExit(main())
