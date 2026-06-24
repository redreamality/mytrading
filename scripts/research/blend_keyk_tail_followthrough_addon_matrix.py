from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blend_keyk_reclaim2_filtered_tail as blend_tail
import blend_keyk_tail_followthrough_exit_matrix as follow_exit
import blend_keyk_tail_guard_matrix as tail_guard
import blend_keyk_tail_regime_filter_matrix as regime_filter
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "ftadd_base_w0"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    tail_trades = follow_exit._selected_trades(args)
    prices = follow_exit._load_prices(Path(args.data_root), args.adjust, tail_trades)
    trade_sets = _trade_sets(tail_trades, prices, follow_exit._rules(args.rules))
    rows = _run_matrix(base_curves, base_summary, tail_trades, trade_sets, prices, args)
    _write_outputs(out_dir, rows, trade_sets, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Follow-through add-on sleeve matrix for score-bin KeyK tail.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_followthrough_addon_matrix")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--rules", default="5:0.03,5:0.05,10:0.03,10:0.05,10:0.08,15:0.05,15:0.08")
    p.add_argument("--base-tail-weight", type=float, default=0.10)
    p.add_argument("--addon-weights", default="0.02,0.05,0.08")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _trade_sets(trades: list[dict[str, Any]], prices: dict[str, pd.DataFrame], rules: list[tuple[str, int, float]]) -> dict[str, list[dict[str, Any]]]:
    return {name: [t for t in (_addon_trade(row, prices[row["code"]], days, gain) for row in trades) if t] for name, days, gain in rules}


def _addon_trade(trade: dict[str, Any], df: pd.DataFrame, observe_days: int, min_gain: float) -> dict[str, Any] | None:
    idx = follow_exit._date_index(df, trade["buy_date"])
    sell_idx = follow_exit._date_index(df, trade["sell_date"])
    if idx is None or sell_idx is None or sell_idx <= idx + 1:
        return None
    future = df.iloc[idx + 1: min(idx + 1 + observe_days, sell_idx)]
    hit = future[future["high"].astype(float).ge(float(trade["buy_price"]) * (1.0 + min_gain))]
    if hit.empty:
        return None
    buy = hit.iloc[0]
    trigger_idx = follow_exit._date_index(df, str(buy["date"]))
    buy_idx = None if trigger_idx is None else trigger_idx + 1
    if buy_idx is None or buy_idx >= sell_idx:
        return None
    buy = df.iloc[buy_idx]
    buy_price = float(buy["close"])
    if "open" in buy:
        buy_price = float(buy["open"])
    if buy_price <= 0:
        return None
    item = dict(trade)
    item.update({
        "buy_date": str(buy["date"]),
        "buy_price": buy_price,
        "return": float(trade["sell_price"]) / buy_price - 1.0,
        "holding_days": max(1, sell_idx - (buy_idx if buy_idx is not None else idx)),
        "reason_key": "followthrough_addon",
        "exit_reason": "followthrough_addon",
        "trigger_date": str(hit.iloc[0]["date"]),
        "source_buy_date": trade["buy_date"],
        "source_buy_price": trade["buy_price"],
    })
    return item


def _run_matrix(base_curves, base_summary, tail_trades, addon_sets, prices, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        rows.append(_row(BASE_VARIANT, window, start, end, _base_series(base), base_summary[window], 0, 0, 0.0, 0.0))
    for rule, addons in sorted(addon_sets.items()):
        for addon_weight in blend_tail._weights(args.addon_weights):
            variant = _variant(rule, args.base_tail_weight, addon_weight)
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                _, tail_series, tail_count = blend_tail._tail_curve(base, tail_trades, prices, start, end, args)
                _, addon_series, addon_count = blend_tail._tail_curve(base, addons, prices, start, end, args)
                series = _blend(base, tail_series, addon_series, args.base_tail_weight, addon_weight)
                rows.append(_row(variant, window, start, end, series, base_summary[window], tail_count, addon_count, args.base_tail_weight, addon_weight))
    return rows


def _base_series(base_points) -> np.ndarray:
    return np.array([float(p["equity"]) for p in base_points if p["point"] != "start"], dtype=float)


def _blend(base_points, tail_series: np.ndarray, addon_series: np.ndarray, tail_weight: float, addon_weight: float) -> np.ndarray:
    base = _base_series(base_points)
    return base * (1.0 - tail_weight - addon_weight) + tail_series * tail_weight + addon_series * addon_weight


def _row(variant: str, window: str, start: str, end: str, series: np.ndarray, base, tail_count: int, addon_count: int, tail_weight: float, addon_weight: float) -> dict[str, Any]:
    return {"variant": variant, "window": window, "start": start, "end": end, "tail_weight": tail_weight, "addon_weight": addon_weight, "total_return": float(series[-1] - 1.0), "max_drawdown": blend_tail._max_drawdown(series), "sharpe_ratio": blend_tail._sharpe(series), "base_trades": base["trades"], "tail_trades": tail_count, "addon_trades": addon_count, "total_trades": int(base["trades"]) + tail_count + addon_count}


def _variant(rule: str, tail_weight: float, addon_weight: float) -> str:
    return f"ftadd_{rule}_tail{int(tail_weight * 100)}_plus{int(addon_weight * 100)}"


def _year_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({str(row["start"])[:4] for row in rows}):
        subset = [row for row in rows if str(row["start"]).startswith(year)]
        out.extend({"scope": f"start_year_{year}", **row} for row in feature_matrix._aggregate(subset))
    return out


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], addon_sets, args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = _year_summary(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    feature_matrix._write_csv(out_dir / "addon_counts.csv", [{"rule": k, "addon_trades": len(v)} for k, v in addon_sets.items()])
    (out_dir / "summary.json").write_text(json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_recommendation(out_dir / "recommendation.md", scoped, yearly)


def _write_recommendation(path: Path, scoped: list[dict[str, Any]], yearly: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(scoped)
    yf = pd.DataFrame(yearly)
    clean = df[df["scope"].eq("clean_pre_2025") & df["variant"].str.startswith("ftadd_")].sort_values(["window_profit_factor", "avg_return"], ascending=[False, False])
    all_scope = df[df["scope"].eq("all") & df["variant"].str.startswith("ftadd_")]
    weak = yf[yf["scope"].eq("start_year_2021")].sort_values("window_profit_factor", ascending=False)
    lines = ["# KeyK Tail Follow-Through Add-On Matrix", "", "## Decision", ""]
    best = clean.iloc[0]
    all_row = all_scope[all_scope["variant"].eq(best["variant"])].iloc[0]
    lines.append(f"- Best clean add-on: `{best['variant']}` clean PF {best['window_profit_factor']:.2f}, all PF {all_row['window_profit_factor']:.2f}, clean DD {best['worst_drawdown']:.2%}.")
    if not weak.empty:
        top = weak.iloc[0]
        lines.append(f"- Best start-year 2021 add-on: `{top['variant']}` PF {top['window_profit_factor']:.2f}, avg {top['avg_return']:.2%}.")
    lines.extend(["", "## Best Clean Pre-2025", ""])
    lines.extend(clean.head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## Start-Year 2021", ""])
    lines.extend(weak.head(12).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
