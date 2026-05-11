from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.config import load_strategies_config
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
    data = load_kline_data(
        MarketDataPaths(Path(args.data_root)),
        adjust="qfq",
        limit=(args.limit or None),
    )
    params = load_strategies_config().get("bbi_kdj", {}).get("params", {})
    rows = []
    for variant in VARIANTS:
        print(f"running {variant}...", flush=True)
        result = BacktestEngine(BacktestConfig()).run(
            StopVariantStrategy(variant, **params),
            data,
            args.start,
            args.end,
        )
        row = _summary_row(variant, result)
        rows.append(row)
        print(_format_row(row), flush=True)
        _write_trades(out_dir / f"{variant}_trades.csv", result.trades)
    _write_summary(out_dir, rows, args)
    return 0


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
