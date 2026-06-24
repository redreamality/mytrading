from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_keyk_big_bullish_sleeve_walkforward as walkforward

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.trade_dashboard import generate_trade_dashboard
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.backtest.signal_cache import normalize_input_dates
from mytrading.market_data.paths import MarketDataPaths


HORIZONS = (30, 60, 120)
THRESHOLDS = (0.10, 0.20, 0.30, 0.50)
BINS = [-np.inf, 0.0, 0.10, 0.20, 0.30, 0.50, np.inf]
BIN_LABELS = ["<=0%", "0-10%", "10-20%", "20-30%", "30-50%", "50%+"]


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(
        load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=args.limit or None)
    )
    days = collect_trading_days(data, parse_date(args.start), parse_date(args.end))
    entries = pd.read_csv(args.entries, dtype={"code": str}, encoding="utf-8-sig")
    signal_entries = _entries(entries, "key_entry_signal")
    reclaim_entries = _entries(entries, "key_entry_reclaim2")
    signal_result = _run(signal_entries, data, days, args)
    reclaim_result = _run(reclaim_entries, data, days, args)
    kept_keys = _source_keys(reclaim_entries)
    signal_keys = _source_keys(signal_entries)
    groups = _classify(signal_entries, kept_keys)
    detail = _forward_detail(groups, data, days)
    _write_table(out_dir / "event_forward_detail.csv", detail)
    stats = _event_stats(detail)
    _write_table(out_dir / "event_forward_stats.csv", stats)
    _write_table(out_dir / "event_forward_distribution.csv", _distribution(detail))
    reports = _write_reports(out_dir, signal_result, reclaim_result, signal_keys - kept_keys, args)
    generate_trade_dashboard(
        report_path=reports["filtered_signal"], data_root=Path(args.data_root),
        output_path=out_dir / "filtered_signal_dashboard.html", adjust=args.adjust,
        pre_days=args.dashboard_pre_days, post_days=args.dashboard_post_days,
        max_cases=args.dashboard_max_cases,
    )
    _write_readme(out_dir, stats, signal_result, reclaim_result)
    print(json.dumps({"out_dir": str(out_dir), "events": len(detail)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Analyze signal entries filtered by key_k reclaim2 confirmation.")
    p.add_argument("--output", default="artifacts/research/keyk_entry_confirmation_effects")
    p.add_argument("--entries", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/entries.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--start", default="2020-01-01")
    p.add_argument("--end", default="2026-05-08")
    p.add_argument("--key-stop", type=float, default=0.05)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--initial-capital", type=float, default=100000.0)
    p.add_argument("--dashboard-pre-days", type=int, default=25)
    p.add_argument("--dashboard-post-days", type=int, default=20)
    p.add_argument("--dashboard-max-cases", type=int, default=80)
    return p.parse_args()


def _entries(entries: pd.DataFrame, variant: str) -> pd.DataFrame:
    return entries[entries["variant"].eq(variant)].copy()


def _source_keys(entries: pd.DataFrame) -> set[tuple[str, str]]:
    return {(str(r.code), str(r.signal_date)) for r in entries.itertuples()}


def _classify(signal_entries: pd.DataFrame, kept: set[tuple[str, str]]) -> list[dict[str, Any]]:
    rows = []
    for r in signal_entries.itertuples():
        key = (str(r.code), str(r.signal_date))
        rows.append({"group": "kept_by_reclaim2" if key in kept else "filtered_by_reclaim2", "code": key[0], "signal_date": key[1], "confirm_date": str(r.confirm_date)})
    return rows


def _run(entries: pd.DataFrame, data, days, args):
    index: dict = {}
    for r in entries.itertuples():
        index.setdefault(pd.Timestamp(r.confirm_date).date(), []).append(str(r.code))
    config = BacktestConfig(
        initial_capital=args.initial_capital,
        max_positions=5,
        position_size=0.2,
        holding_days=5,
        stop_loss=args.key_stop,
    )
    return BacktestEngine(config).run(walkforward._key_strategy(), data, args.start, args.end, trading_days=days, signal_index=index)


def _forward_detail(groups, data, days) -> list[dict[str, Any]]:
    next_day = {days[i]: days[i + 1] for i in range(len(days) - 1)}
    rows = []
    for item in groups:
        signal_day = pd.Timestamp(item["signal_date"]).date()
        buy_day = next_day.get(signal_day)
        df = data.get(item["code"])
        if df is None or buy_day is None:
            continue
        dates = pd.to_datetime(df["date"]).dt.date
        matches = np.flatnonzero(dates == buy_day)
        if len(matches) == 0:
            continue
        idx = int(matches[0])
        buy_open = float(df.iloc[idx]["open"])
        row = {**item, "buy_date": buy_day.isoformat(), "buy_open": buy_open}
        for horizon in HORIZONS:
            future = df.iloc[idx + 1:idx + 1 + horizon]
            row[f"valid_{horizon}d"] = len(future) >= horizon
            if len(future) < horizon:
                row[f"max_gain_{horizon}d"] = ""
                row[f"days_to_max_{horizon}d"] = ""
                continue
            highs = future["high"].to_numpy(dtype=float)
            pos = int(np.nanargmax(highs))
            row[f"max_gain_{horizon}d"] = float(highs[pos] / buy_open - 1.0)
            row[f"days_to_max_{horizon}d"] = pos + 1
        rows.append(row)
    return rows


def _event_stats(detail: list[dict[str, Any]]) -> list[dict[str, Any]]:
    df = pd.DataFrame(detail)
    rows = []
    for group, subset in df.groupby("group", sort=True):
        for horizon in HORIZONS:
            valid = subset[subset[f"valid_{horizon}d"].astype(bool)]
            gains = pd.to_numeric(valid[f"max_gain_{horizon}d"], errors="coerce").dropna()
            row = {"group": group, "horizon_days": horizon, "n": int(len(gains))}
            for threshold in THRESHOLDS:
                row[f"hit_{int(threshold * 100)}pct"] = _rate(gains >= threshold)
            row.update({"no_gain_rate": _rate(gains <= 0), "mean_max_gain": _val(gains.mean()), "median_max_gain": _val(gains.median())})
            rows.append(row)
    return rows


def _distribution(detail: list[dict[str, Any]]) -> list[dict[str, Any]]:
    df = pd.DataFrame(detail)
    rows = []
    for group, subset in df.groupby("group", sort=True):
        for horizon in HORIZONS:
            gains = pd.to_numeric(subset[f"max_gain_{horizon}d"], errors="coerce").dropna()
            counts = pd.cut(gains, bins=BINS, labels=BIN_LABELS, right=True).value_counts(sort=False)
            for label in BIN_LABELS:
                count = int(counts.get(label, 0))
                rows.append({"group": group, "horizon_days": horizon, "bucket": label, "count": count, "pct": round(count / len(gains), 6) if len(gains) else ""})
    return rows


def _write_reports(out_dir: Path, signal_result, reclaim_result, filtered_keys: set[tuple[str, str]], args) -> dict[str, Path]:
    paths = {}
    for name, result, keys in (("signal", signal_result, None), ("reclaim2", reclaim_result, None), ("filtered_signal", signal_result, filtered_keys)):
        trades = [t.to_dict() for t in result.trades]
        equity = [{"date": str(d).split()[0], "equity": float(v)} for d, v in result.equity_curve]
        metrics = asdict(result.metrics)
        if keys is not None:
            trades = [t for t in trades if (str(t["code"]), str(t.get("buy_signal_date"))) in keys]
            metrics = _trade_metrics(trades)
            equity = []
        payload = _report_payload(name, result, trades, metrics, equity)
        path = out_dir / f"{name}_report.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        paths[name] = path
    return paths


def _report_payload(name: str, result, trades: list[dict[str, Any]], metrics: dict[str, Any], equity) -> dict[str, Any]:
    return {"strategy": name, "period": {"start": result.start_date, "end": result.end_date}, "metrics": metrics, "equity_curve": equity, "trades": trades}


def _trade_metrics(trades: list[dict[str, Any]]) -> dict[str, Any]:
    returns = [float(t.get("return", 0.0)) for t in trades]
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r < 0]
    gross_loss = abs(sum(losses))
    return {
        "total_return": float(np.mean(returns)) if returns else 0.0,
        "annualized_return": 0.0,
        "win_rate": len(wins) / len(returns) if returns else 0.0,
        "max_drawdown": 0.0,
        "sharpe_ratio": 0.0,
        "total_trades": len(returns),
        "profit_factor": (sum(wins) / gross_loss) if gross_loss else (999.0 if wins else 0.0),
    }


def _write_readme(out_dir: Path, stats, signal_result, reclaim_result) -> None:
    lines = ["# KeyK Entry Confirmation Effects", "", "## Forward Max Gain", ""]
    lines.extend(pd.DataFrame(stats).to_markdown(index=False).splitlines())
    lines.extend(["", "## Continuous Key Leg", "", f"- signal trades: {signal_result.metrics.total_trades}, PF {signal_result.metrics.profit_factor:.2f}, return {signal_result.metrics.total_return:.2%}", f"- reclaim2 trades: {reclaim_result.metrics.total_trades}, PF {reclaim_result.metrics.profit_factor:.2f}, return {reclaim_result.metrics.total_return:.2%}", "", "Filtered signal dashboard: `filtered_signal_dashboard.html`", ""])
    (out_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")


def _write_table(path: Path, rows: list[dict[str, Any]]) -> None:
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


def _rate(mask) -> float | str:
    return round(float(mask.mean()), 6) if len(mask) else ""


def _val(value) -> float | str:
    return round(float(value), 6) if pd.notna(value) else ""


if __name__ == "__main__":
    raise SystemExit(main())
