from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import normalize_input_dates
from mytrading.config import load_strategies_config
from mytrading.factors.zhixing_lines import ZX_WHITE_COLUMN, ZX_YELLOW_COLUMN
from mytrading.indicators import compute_zx_lines
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths

try:
    from stable_lady_stop_variants import VARIANTS, VARIANT_DESCRIPTIONS, StopVariantStrategy
except ModuleNotFoundError:
    from scripts.research.stable_lady_stop_variants import VARIANTS, VARIANT_DESCRIPTIONS, StopVariantStrategy


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare stable lady stop-loss variants.")
    parser.add_argument("--start", default="2025-10-01")
    parser.add_argument("--end", default="2026-03-31")
    parser.add_argument("--output", default="artifacts/backtest/stable_lady_stop_methods")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--limit", type=int, default=0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(
        MarketDataPaths(Path(args.data_root)),
        adjust="qfq",
        limit=(args.limit or None),
    ))
    params = load_strategies_config().get("bbi_kdj", {}).get("params", {})
    start, end = parse_date(args.start), parse_date(args.end)
    trading_days = collect_trading_days(data, start, end)
    _add_zhixing_columns(data)
    signal_table = _precompute_signal_table(data, params, trading_days)
    signal_index = _build_signal_index(signal_table)
    signal_count = sum(len(dates) for dates in signal_table.values())
    print(f"precomputed signals: stocks={len(signal_table)} signals={signal_count}", flush=True)
    rows = []
    for variant in VARIANTS:
        print(f"running {variant}...", flush=True)
        result = BacktestEngine(BacktestConfig()).run(
            StopVariantStrategy(variant, signal_table=signal_table, **params),
            data,
            args.start,
            args.end,
            trading_days=trading_days,
            signal_index=signal_index,
        )
        row = _summary_row(variant, result)
        rows.append(row)
        print(_format_row(row), flush=True)
        _write_trades(out_dir / f"{variant}_trades.csv", result.trades)
    _write_summary(out_dir, rows, args)
    return 0


def _add_zhixing_columns(data: dict[str, pd.DataFrame]) -> None:
    for df in data.values():
        if df.empty or {ZX_WHITE_COLUMN, ZX_YELLOW_COLUMN}.issubset(df.columns):
            continue
        white_line, yellow_line = compute_zx_lines(df)
        df[ZX_WHITE_COLUMN] = white_line
        df[ZX_YELLOW_COLUMN] = yellow_line


def _precompute_signal_table(
    data: dict[str, pd.DataFrame],
    params: dict[str, Any],
    trading_days: list[date],
) -> dict[str, list[date]]:
    if not trading_days:
        return {}
    strategy = StopVariantStrategy("tick_close", **params)
    return strategy.precompute_signals(data, trading_days) or {}


def _build_signal_index(signal_table: dict[str, list[date]]) -> dict[date, list[str]]:
    date_to_codes: dict[date, list[str]] = {}
    for code, dates in signal_table.items():
        for signal_date in dates:
            date_to_codes.setdefault(signal_date, []).append(code)
    return date_to_codes


def _summary_row(variant: str, result) -> dict[str, Any]:
    m = result.metrics
    return {
        "variant": variant,
        "total_return": m.total_return,
        "annualized_return": m.annualized_return,
        "win_rate": m.win_rate,
        "max_drawdown": m.max_drawdown,
        "sharpe_ratio": m.sharpe_ratio,
        "profit_factor": m.profit_factor,
        "total_trades": m.total_trades,
        "avg_holding_days": m.avg_holding_days,
    }


def _format_row(row: dict[str, Any]) -> str:
    return (
        f"  return={row['total_return']:.2%} dd={row['max_drawdown']:.2%} "
        f"win={row['win_rate']:.2%} trades={row['total_trades']} "
        f"pf={row['profit_factor']:.2f} sharpe={row['sharpe_ratio']:.2f}"
    )


def _write_trades(path: Path, trades) -> None:
    rows = [trade.to_dict() for trade in trades]
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_summary(out_dir: Path, rows: list[dict[str, Any]], args: argparse.Namespace) -> None:
    rows.sort(key=lambda item: item["total_return"], reverse=True)
    with (out_dir / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    (out_dir / "summary.json").write_text(
        json.dumps({"start": args.start, "end": args.end, "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_report(out_dir / "README.md", rows, args)


def _write_report(path: Path, rows: list[dict[str, Any]], args: argparse.Namespace) -> None:
    lines = [
        "# 稳定版少妇战法止损组合回测对比",
        "",
        f"回测区间：{args.start} 至 {args.end}",
        "",
        "## 止损变体",
        "",
        "| 变体 | 含义 |",
        "| --- | --- |",
    ]
    lines += [f"| `{name}` | {VARIANT_DESCRIPTIONS.get(name, '')} |" for name in VARIANTS]
    lines += ["", "## 汇总", "", "| 变体 | 总收益 | 年化 | 最大回撤 | 胜率 | 盈亏比 | 交易数 |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(
            f"| `{row['variant']}` | {row['total_return']:.2%} | "
            f"{row['annualized_return']:.2%} | {row['max_drawdown']:.2%} | "
            f"{row['win_rate']:.2%} | {row['profit_factor']:.2f} | {row['total_trades']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
