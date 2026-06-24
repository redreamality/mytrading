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
import blend_keyk_tail_guard_matrix as tail_guard
import blend_keyk_tail_score_bin_exit_matrix as scorebin
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "follow_base_w0"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    selected = _selected_trades(args)
    prices = _load_prices(Path(args.data_root), args.adjust, selected)
    trade_sets = _trade_sets(selected, prices, _rules(args.rules))
    rows = _run_matrix(base_curves, base_summary, trade_sets, prices, args)
    _write_outputs(out_dir, rows, trade_sets, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Path-dependent follow-through exit matrix for score-bin KeyK tail.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_followthrough_exit_matrix")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--rules", default="5:0.03,5:0.05,10:0.03,10:0.05,10:0.08,15:0.05,15:0.08")
    p.add_argument("--tail-weights", default="0.05,0.10,0.15")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _selected_trades(args: argparse.Namespace) -> list[dict[str, Any]]:
    trades = scorebin._read_tail_trades(Path(args.tail_trades), scorebin.TAIL_VARIANTS)
    scored = scorebin._attach_scores(trades, Path(args.scores), args.score_lte)
    grouped = scorebin._group_by_event(scored)
    return scorebin._selected_trades(grouped, args.scorebin_rule)


def _load_prices(data_root: Path, adjust: str, trades: list[dict[str, Any]]) -> dict[str, pd.DataFrame]:
    out = {}
    for code in sorted({row["code"] for row in trades}):
        path = data_root / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
        df = pd.read_csv(path, encoding="utf-8-sig")
        df["date"] = pd.to_datetime(df["date"]).dt.date
        out[code] = df.set_index("date", drop=False)
    return out


def _rules(raw: str) -> list[tuple[str, int, float]]:
    return [(f"d{int(day)}_g{int(float(gain) * 100)}", int(day), float(gain)) for day, gain in (item.split(":") for item in raw.split(",") if item.strip())]


def _trade_sets(trades: list[dict[str, Any]], prices: dict[str, pd.DataFrame], rules: list[tuple[str, int, float]]) -> dict[str, list[dict[str, Any]]]:
    out = {"ref": trades}
    for name, days, min_gain in rules:
        out[name] = [_followthrough_trade(trade, prices[trade["code"]], days, min_gain) for trade in trades]
    return out


def _followthrough_trade(trade: dict[str, Any], df: pd.DataFrame, observe_days: int, min_gain: float) -> dict[str, Any]:
    idx = _date_index(df, trade["buy_date"])
    if idx is None or int(trade["holding_days"]) <= observe_days:
        return dict(trade)
    future = df.iloc[idx + 1: idx + 1 + observe_days]
    if len(future) < observe_days:
        return dict(trade)
    max_gain = float(future["high"].max()) / float(trade["buy_price"]) - 1.0
    if max_gain >= min_gain:
        return dict(trade)
    sell = future.iloc[-1]
    item = dict(trade)
    item.update({
        "sell_date": str(sell["date"]),
        "sell_price": float(sell["close"]),
        "return": float(sell["close"]) / float(trade["buy_price"]) - 1.0,
        "holding_days": observe_days,
        "reason_key": "weak_followthrough",
        "exit_reason": "weak_followthrough",
    })
    return item


def _date_index(df: pd.DataFrame, day: str) -> int | None:
    matches = np.flatnonzero(df["date"].to_numpy() == pd.Timestamp(day).date())
    return int(matches[0]) if len(matches) else None


def _run_matrix(base_curves, base_summary, trade_sets, prices, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        series = np.array([float(p["equity"]) for p in base if p["point"] != "start"], dtype=float)
        rows.append(blend_tail._row(BASE_VARIANT, window, start, end, series, base_summary[window], 0, 0.0))
    for rule, trades in sorted(trade_sets.items()):
        for weight in blend_tail._weights(args.tail_weights):
            variant = _variant(rule, weight)
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                points, tail_series, tail_count = blend_tail._tail_curve(base, trades, prices, start, end, args)
                _, series = blend_tail._blend(base, points, tail_series, weight)
                rows.append(blend_tail._row(variant, window, start, end, series, base_summary[window], tail_count, weight))
    return rows


def _variant(rule: str, weight: float) -> str:
    return f"ft_{rule}_w{int(weight * 100)}"


def _year_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({str(row["start"])[:4] for row in rows}):
        subset = [row for row in rows if str(row["start"]).startswith(year)]
        out.extend({"scope": f"start_year_{year}", **row} for row in feature_matrix._aggregate(subset))
    return out


def _audit_rows(scoped: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    frame = pd.DataFrame(scoped)
    for _, row in frame[~frame["variant"].str.contains("_ref_") & frame["variant"].str.startswith("ft_")].iterrows():
        ref = _find_ref(frame, str(row["scope"]), str(row["variant"]))
        if ref is None:
            continue
        rows.append({
            "scope": row["scope"], "variant": row["variant"],
            "pf": row["window_profit_factor"], "pf_delta_vs_ref": row["window_profit_factor"] - ref["window_profit_factor"],
            "payoff": row["payoff_ratio"], "payoff_delta_vs_ref": row["payoff_ratio"] - ref["payoff_ratio"],
            "avg_return": row["avg_return"], "avg_return_delta_vs_ref": row["avg_return"] - ref["avg_return"],
            "worst_drawdown": row["worst_drawdown"], "dd_delta_vs_ref": row["worst_drawdown"] - ref["worst_drawdown"],
        })
    return rows


def _find_ref(frame: pd.DataFrame, scope: str, variant: str) -> dict[str, Any] | None:
    weight = variant.rsplit("_w", 1)[-1]
    cur = frame[frame["scope"].eq(scope) & frame["variant"].eq(f"ft_ref_w{weight}")]
    return None if cur.empty else cur.iloc[0].to_dict()


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], trade_sets, args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = _year_summary(rows)
    audit = _audit_rows(scoped)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    feature_matrix._write_csv(out_dir / "followthrough_audit.csv", audit)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "trade_sets": {k: len(v) for k, v in trade_sets.items()}, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_recommendation(out_dir / "recommendation.md", scoped, audit)


def _write_recommendation(path: Path, scoped: list[dict[str, Any]], audit: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(scoped)
    adf = pd.DataFrame(audit)
    clean = df[df["scope"].eq("clean_pre_2025") & df["variant"].str.startswith("ft_")].sort_values(["window_profit_factor", "avg_return"], ascending=[False, False])
    improving = adf[(adf["scope"].eq("clean_pre_2025")) & (adf["pf_delta_vs_ref"].gt(0)) & (adf["avg_return_delta_vs_ref"].gt(0))]
    lines = ["# KeyK Tail Follow-Through Exit Matrix", "", "## Decision", ""]
    if not improving.empty:
        best = improving.sort_values(["pf_delta_vs_ref", "avg_return_delta_vs_ref"], ascending=False).iloc[0]
        lines.append(f"- Best clean improvement: `{best['variant']}` PF delta {best['pf_delta_vs_ref']:.2f}, avg delta {best['avg_return_delta_vs_ref']:.2%}.")
    else:
        lines.append("- No follow-through exit improved both clean PF and average return versus the same-weight reference.")
    lines.extend(["", "## Best Clean Pre-2025", ""])
    lines.extend(clean.head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## Clean Deltas vs Reference", ""])
    lines.extend(adf[adf["scope"].eq("clean_pre_2025")].sort_values("pf_delta_vs_ref", ascending=False).head(12).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
