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
import analyze_keyk_big_bullish_regime as regime
import blend_keyk_reclaim2_filtered_tail as blend_tail
import blend_keyk_tail_guard_matrix as tail_guard
import blend_keyk_tail_score_exit_matrix as score_exit
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE_VARIANT = "scoreexit_base_w0"
RULES = (
    ("none", ()),
    ("hs300_ret60_ge0", ("sh000300_ret60_ge0",)),
    ("zz500_ret60_ge0", ("sh000905_ret60_ge0",)),
    ("cyb_ret60_ge0", ("sz399006_ret60_ge0",)),
    ("hs300_zz500_ret60_ge0", ("sh000300_ret60_ge0", "sh000905_ret60_ge0")),
    ("hs300_above_ma60", ("sh000300_above_ma60",)),
    ("zz500_above_ma60", ("sh000905_above_ma60",)),
    ("hs300_zz500_above_ma60", ("sh000300_above_ma60", "sh000905_above_ma60")),
    ("hs300_ma60_and_ret60", ("sh000300_above_ma60", "sh000300_ret60_ge0")),
    ("zz500_ma60_and_ret60", ("sh000905_above_ma60", "sh000905_ret60_ge0")),
)


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = blend_tail._read_curves(Path(args.base_curves), blend_tail.BASE)
    base_summary = blend_tail._read_base_summary(Path(args.base_summary), blend_tail.BASE)
    trades = score_exit._read_tail_trades(Path(args.tail_trades), [args.tail_variant])
    scored = score_exit._attach_scores(trades, Path(args.scores), args.score_lte)
    enriched = _attach_regime(scored, _read_indexes(Path(args.data_root)))
    prices = blend_tail._load_prices(Path(args.data_root), args.adjust, enriched)
    rows = _run_matrix(base_curves, base_summary, enriched, prices, args)
    _write_outputs(out_dir, rows, enriched, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Market-regime filter matrix for score-filtered key_k tail sleeve.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_regime_filter_matrix")
    p.add_argument("--tail-variant", default="time120")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--tail-weights", default="0.05,0.10,0.15")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _read_indexes(data_root: Path) -> dict[str, pd.DataFrame]:
    return {code: regime._read_index(data_root / "index" / f"{code}.csv") for code in regime.INDEX_CODES}


def _attach_regime(trades: list[dict[str, Any]], indexes: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    return [{**trade, **_regime_features(indexes, pd.Timestamp(trade["buy_signal_date"]))} for trade in trades]


def _regime_features(indexes: dict[str, pd.DataFrame], day: pd.Timestamp) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for code, df in indexes.items():
        state = regime._state_at(df, day)
        out[f"{code}_ret60"] = state.ret60
        out[f"{code}_ret120"] = state.ret120
        out[f"{code}_above_ma60"] = state.above_ma60
        out[f"{code}_ret60_ge0"] = state.ret60 >= 0
    return out


def _run_matrix(base_curves, base_summary, trades, prices, args) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for window, base in sorted(base_curves.items()):
        start, end = base_summary[window]["start"], base_summary[window]["end"]
        series = np.array([float(p["equity"]) for p in base if p["point"] != "start"], dtype=float)
        rows.append(blend_tail._row(BASE_VARIANT, window, start, end, series, base_summary[window], 0, 0.0))
    for name, tokens in RULES:
        filtered = [trade for trade in trades if _passes(trade, tokens)]
        for weight in blend_tail._weights(args.tail_weights):
            variant = _variant(name, args.tail_variant, args.score_lte, weight)
            for window, base in sorted(base_curves.items()):
                start, end = base_summary[window]["start"], base_summary[window]["end"]
                points, tail_series, tail_count = blend_tail._tail_curve(base, filtered, prices, start, end, args)
                _, series = blend_tail._blend(base, points, tail_series, weight)
                rows.append(blend_tail._row(variant, window, start, end, series, base_summary[window], tail_count, weight))
    return rows


def _passes(row: dict[str, Any], tokens: tuple[str, ...]) -> bool:
    return all(bool(row.get(token)) for token in tokens)


def _variant(rule: str, tail_variant: str, score_lte: float, weight: float) -> str:
    score = str(score_lte).replace(".", "p").rstrip("0").rstrip("p")
    suffix = f"w{int(weight * 100)}"
    if rule == "none":
        return f"score_lte{score}_{tail_variant}_{suffix}"
    return f"regime_{rule}_{suffix}"


def _write_outputs(out_dir: Path, rows: list[dict[str, Any]], trades: list[dict[str, Any]], args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = _yearly_aggregates(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    feature_matrix._write_csv(out_dir / "tail_regime_features.csv", _feature_export(trades))
    (out_dir / "summary.json").write_text(
        json.dumps({"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_recommendation(out_dir / "recommendation.md", scoped, yearly)


def _yearly_aggregates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({int(str(row["start"])[:4]) for row in rows}):
        subset = [row for row in rows if int(str(row["start"])[:4]) == year]
        out.extend({"scope": f"start_year_{year}", **row} for row in feature_matrix._aggregate(subset))
    return out


def _feature_export(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    keys = ["code", "buy_signal_date", "return", "score", "sh000300_ret60", "sh000905_ret60", "sz399006_ret60"]
    return [{key: row.get(key, "") for key in keys} for row in trades]


def _write_recommendation(path: Path, scoped: list[dict[str, Any]], yearly: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(scoped)
    yf = pd.DataFrame(yearly)
    clean = df[df["scope"].eq("clean_pre_2025") & ~df["variant"].eq(BASE_VARIANT)].copy()
    robust = clean[
        clean["worst_return"].ge(-0.03) & clean["worst_drawdown"].le(0.04) & clean["window_profit_factor"].ge(2.5)
    ].sort_values(["avg_return", "window_profit_factor"], ascending=False)
    ranked = clean.sort_values(["window_profit_factor", "avg_return", "worst_return"], ascending=[False, False, False])
    choice = (robust if not robust.empty else ranked).iloc[0]
    lines = ["# KeyK Tail Regime Filter Matrix", "", "## Decision", ""]
    lines.append(
        f"- Best clean pre-2025 candidate: `{choice['variant']}` PF {choice['window_profit_factor']:.2f}, "
        f"payoff {choice['payoff_ratio']:.2f}, avg {choice['avg_return']:.2%}, "
        f"worst {choice['worst_return']:.2%}, DD {choice['worst_drawdown']:.2%}."
    )
    if not yf[yf["scope"].eq("start_year_2021")].empty:
        weak_best = yf[yf["scope"].eq("start_year_2021")].sort_values("window_profit_factor", ascending=False).iloc[0]
        lines.append(
            f"- Best start-year 2021 variant: `{weak_best['variant']}` PF "
            f"{weak_best['window_profit_factor']:.2f}, avg {weak_best['avg_return']:.2%}, "
            f"worst {weak_best['worst_return']:.2%}."
        )
    lines.extend(["", "## Best Clean Pre-2025", ""])
    lines.extend(ranked.head(12).to_markdown(index=False).splitlines())
    if not yf[yf["scope"].eq("start_year_2021")].empty:
        lines.extend(["", "## Start-Year 2021", ""])
        lines.extend(
            yf[yf["scope"].eq("start_year_2021")]
            .sort_values("window_profit_factor", ascending=False)
            .head(12)
            .to_markdown(index=False)
            .splitlines()
        )
    lines.extend(["", "## Robust Candidates", ""])
    lines.extend((robust if not robust.empty else ranked.head(0)).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
