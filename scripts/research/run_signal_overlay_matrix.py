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
from mytrading.backtest.report import generate_json_report
from mytrading.backtest.signal_cache import normalize_input_dates
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy


WINDOWS = (
    ("2024H1", "2024-01-01", "2024-06-30"),
    ("2024H2", "2024-07-01", "2024-12-31"),
    ("2025H1", "2025-01-01", "2025-06-30"),
    ("2025H2", "2025-07-01", "2025-12-31"),
    ("2026YTD", "2026-01-01", "2026-05-08"),
)

DEFAULT_BASES = "bbi_kdj,zhixing_b2_eager_move,zhixing_b2_key_k"
DEFAULT_OVERLAYS = "big_bullish"


class OverlayStrategy:
    def __init__(self, base, overlay_name: str) -> None:
        self.base = base
        self.overlay_name = overlay_name
        self.name = f"{base.name}_with_{overlay_name}"
        self.description = f"{base.description} + {overlay_name}"

    def __getattr__(self, name: str):
        return getattr(self.base, name)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run signal overlay matrix.")
    parser.add_argument("--bases", default=DEFAULT_BASES)
    parser.add_argument("--overlays", default=DEFAULT_OVERLAYS)
    parser.add_argument("--output", default="artifacts/backtest/signal_overlay_matrix")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = MarketDataPaths(Path(args.data_root))
    data = normalize_input_dates(load_kline_data(paths, adjust=args.adjust, limit=(args.limit or None)))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    rows: list[dict[str, Any]] = []
    for overlay_name in _names(args.overlays):
        overlay = _precompute(overlay_name, data, all_days)
        if overlay is None:
            rows.append(_skip_row(overlay_name, "overlay has no precompute_signals"))
            _write_outputs(out_dir, rows)
            continue
        for base_name in _names(args.bases):
            base = _precompute(base_name, data, all_days)
            if base is None:
                rows.append(_skip_row(f"{base_name}+{overlay_name}", "base has no precompute_signals"))
                continue
            rows.extend(_run_overlay(base_name, overlay_name, base, overlay, data, all_days, out_dir))
            _write_outputs(out_dir, rows)
    _write_outputs(out_dir, rows)
    return 0


def _names(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _precompute(name: str, data: dict, days: list[date]) -> tuple[Any, dict[str, list[date]]] | None:
    params = load_strategies_config().get(name, {}).get("params", {})
    strategy = get_strategy(name, **params)
    table = strategy.precompute_signals(data, days)
    if table is None:
        return None
    return strategy, table


def _run_overlay(base_name, overlay_name, base_pair, overlay_pair, data, all_days, out_dir):
    base, base_table = base_pair
    _, overlay_table = overlay_pair
    filtered = _intersect(base_table, overlay_table)
    signal_index = _index(filtered)
    strategy = OverlayStrategy(base, overlay_name)
    rows = []
    for label, start, end in WINDOWS:
        result = BacktestEngine(BacktestConfig()).run(
            strategy, data, start, end, trading_days=all_days, signal_index=signal_index
        )
        name = f"{base_name}_with_{overlay_name}"
        path = out_dir / name / f"{name}_{label}_{start}_{end}.json"
        generate_json_report(
            metrics=result.metrics,
            strategy_name=name,
            start_date=start,
            end_date=end,
            trades=[trade.to_dict() for trade in result.trades],
            output_path=path,
            equity_curve=result.equity_curve,
        )
        row = _row(base_name, overlay_name, label, start, end, result, path)
        rows.append(row)
        logging.info("%s %s ret=%.2f%% trades=%s", name, label, row["total_return"] * 100, row["total_trades"])
    return rows


def _intersect(base: dict[str, list[date]], overlay: dict[str, list[date]]) -> dict[str, list[date]]:
    out: dict[str, list[date]] = {}
    for code, dates in base.items():
        overlay_dates = set(overlay.get(code, []))
        matched = [day for day in dates if day in overlay_dates]
        if matched:
            out[code] = matched
    return out


def _index(table: dict[str, list[date]]) -> dict[date, list[str]]:
    out: dict[date, list[str]] = {}
    for code, dates in table.items():
        for day in dates:
            out.setdefault(day, []).append(code)
    return out


def _row(base, overlay, label, start, end, result, path) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    return {
        "base": base,
        "overlay": overlay,
        "window": label,
        "start": start,
        "end": end,
        "total_return": metrics["total_return"],
        "max_drawdown": metrics["max_drawdown"],
        "sharpe_ratio": metrics["sharpe_ratio"],
        "total_trades": metrics["total_trades"],
        "win_rate": metrics["win_rate"],
        "profit_factor": metrics["profit_factor"],
        "json_path": str(path),
        "status": "ok",
        "note": "",
    }


def _skip_row(name: str, reason: str) -> dict[str, Any]:
    return {
        "base": name,
        "overlay": "",
        "window": "",
        "start": "",
        "end": "",
        "total_return": 0,
        "max_drawdown": 0,
        "sharpe_ratio": 0,
        "total_trades": 0,
        "win_rate": 0,
        "profit_factor": 0,
        "json_path": "",
        "status": "skipped",
        "note": reason,
    }


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with (out_dir / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    (out_dir / "summary.json").write_text(
        json.dumps({"generated_at": datetime.now().isoformat(), "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    raise SystemExit(main())
