from __future__ import annotations

import argparse
import csv
import json
import logging
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.stoploss import TickStopLoss, TrailingStopLoss
from mytrading.strategies import BigBullishStrategy

from run_big_bullish_entry_exit_matrix import WINDOWS
from run_big_bullish_liquidity_matrix import _filter_signal_index


LIQUIDITY_RULES = (
    {"name": "none"},
    {"name": "avg_amount_50m", "min_avg_amount": 50_000_000.0},
    {"name": "amount50m_turnover1pct", "min_avg_amount": 50_000_000.0, "min_avg_turnover": 1.0},
)
EXIT_VARIANTS = (
    {"name": "time_45d", "max_days": 45},
    {"name": "time_60d", "max_days": 60},
    {"name": "time_75d", "max_days": 75},
    {"name": "time_90d", "max_days": 90},
    {"name": "signal_low_stop_60d", "max_days": 60, "stop": "signal_low"},
    {"name": "buy_low_stop_60d", "max_days": 60, "stop": "buy_low"},
    {"name": "lifecycle_60d", "max_days": 60, "lifecycle": True},
    {
        "name": "soft_lifecycle_60d",
        "max_days": 60,
        "lifecycle": True,
        "context": {"patience_days": 4, "fly_activate_profit": 0.08, "fly_pullback_pct": 0.05},
    },
    {"name": "trail_8_5_60d", "max_days": 60, "trail": [0.08, 0.05]},
    {"name": "trail_10_6_60d", "max_days": 60, "trail": [0.10, 0.06]},
)


class ExitVariantStrategy:
    def __init__(self, base: BigBullishStrategy, spec: dict[str, Any]) -> None:
        self.base = base
        self.spec = spec
        self.name = f"{base.name}_{spec['name']}"
        self.description = f"{base.description} + {spec['name']}"

    def __getattr__(self, name: str):
        return getattr(self.base, name)

    def get_stop_loss(self):
        if self.spec.get("stop") == "signal_low":
            return TickStopLoss(tick_buffer=0.05, anchor_key="violent_k_signal_low", use_close=True)
        if self.spec.get("stop") == "buy_low":
            return TickStopLoss(tick_buffer=0.05, anchor_key="entry_buy_bar_low", use_close=True)
        return None

    def get_profit_runner(self):
        if "trail" not in self.spec:
            return None
        activate, pullback = self.spec["trail"]
        return TrailingStopLoss(float(activate), float(pullback), use_close=True)

    def get_entry_context(self, hist):
        context = self.base.get_entry_context(hist)
        context["use_zhixing_lifecycle"] = bool(self.spec.get("lifecycle", False))
        context.update(self.spec.get("context", {}))
        context["exit_variant"] = self.spec["name"]
        return context

    def get_sell_signal(self, position, current_bar: pd.Series, history: pd.DataFrame):
        current_date = pd.Timestamp(current_bar["date"]).date()
        if (current_date - position.buy_date).days >= int(self.spec["max_days"]):
            return True, f"持仓到期: {self.spec['max_days']}天", 1.0
        return False, "", 1.0


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=(args.limit or None)))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    base = BigBullishStrategy(entry_confirm_days=2, entry_low_buffer=0.98)
    signal_index = build_signal_index(base, data, all_days) or {}
    rows: list[dict[str, Any]] = []
    for liquidity in LIQUIDITY_RULES:
        filtered = _filter_signal_index(signal_index, data, liquidity)
        for exit_spec in EXIT_VARIANTS:
            rows.extend(_run_variant(base, exit_spec, liquidity, filtered, data, all_days, args))
            _write_outputs(out_dir, rows, args)
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run big_bullish right-tail exit sensitivity matrix.")
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_exit_sensitivity_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


def _run_variant(base, exit_spec, liquidity, signal_index, data, all_days, args):
    rows = []
    signal_count = sum(len(codes) for codes in signal_index.values())
    strategy = ExitVariantStrategy(base, exit_spec)
    for label, start, end in WINDOWS:
        result = BacktestEngine(_config(args)).run(strategy, data, start, end, trading_days=all_days, signal_index=signal_index)
        row = _row(exit_spec, liquidity, signal_count, label, start, end, result)
        rows.append(row)
        logging.info(
            "%s/%s %s ret=%.2f%% dd=%.2f%% trades=%s",
            liquidity["name"], exit_spec["name"], label,
            row["total_return"] * 100, row["max_drawdown"] * 100, row["total_trades"],
        )
    return rows


def _config(args) -> BacktestConfig:
    return BacktestConfig(initial_capital=args.initial_capital, max_positions=3, position_size=0.20, holding_days=999)


def _row(exit_spec, liquidity, signal_count, label, start, end, result) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    return {
        "entry_variant": "hold_low_2d", "exit_variant": exit_spec["name"],
        "liquidity_variant": liquidity["name"], "max_positions": 3, "position_size": 0.20,
        "signals_all_windows": signal_count, "window": label, "start": start, "end": end,
        "total_return": metrics["total_return"], "max_drawdown": metrics["max_drawdown"],
        "sharpe_ratio": metrics["sharpe_ratio"], "total_trades": metrics["total_trades"],
        "win_rate": metrics["win_rate"], "profit_factor": metrics["profit_factor"],
        "avg_holding_days": metrics["avg_holding_days"],
    }


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], args) -> None:
    with (out_dir / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    payload = {"generated_at": datetime.now().isoformat(), "adjust": args.adjust, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", rows)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    ranked = _aggregate(rows)
    lines = ["# Big Bullish Exit Sensitivity Matrix", "", "## Takeaways", ""]
    if ranked:
        top = ranked[0]
        lines.append(f"- 右尾收益最强：{top['liquidity_variant']} + {top['exit_variant']}，{top['positive_years']}/{top['windows']} 年正收益，平均 {top['avg_return']:.2%}，最大回撤 {top['worst_drawdown']:.2%}。")
    defensive = [r for r in ranked if r["positive_years"] == r["windows"] and r["worst_drawdown"] < 0.10]
    if defensive:
        best_def = defensive[0]
        lines.append(f"- 防守折中：{best_def['liquidity_variant']} + {best_def['exit_variant']}，平均 {best_def['avg_return']:.2%}，最大回撤 {best_def['worst_drawdown']:.2%}。")
    lines.extend(["", "| liquidity | exit | years+ | ret | worst | dd | sharpe | trades |"])
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in ranked:
        lines.append(f"| {row['liquidity_variant']} | {row['exit_variant']} | {row['positive_years']}/{row['windows']} | {row['avg_return']:.2%} | {row['worst_return']:.2%} | {row['worst_drawdown']:.2%} | {row['avg_sharpe']:.2f} | {row['trades']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["liquidity_variant"], row["exit_variant"]), []).append(row)
    out = []
    for (liquidity, exit_name), items in grouped.items():
        returns = [float(i["total_return"]) for i in items]
        out.append({"liquidity_variant": liquidity, "exit_variant": exit_name, "windows": len(items), "positive_years": sum(v > 0 for v in returns), "avg_return": sum(returns) / len(returns), "worst_return": min(returns), "worst_drawdown": max(float(i["max_drawdown"]) for i in items), "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items), "trades": sum(int(i["total_trades"]) for i in items)})
    return sorted(out, key=lambda item: (item["positive_years"], item["avg_return"], -item["worst_drawdown"]), reverse=True)


if __name__ == "__main__":
    raise SystemExit(main())
