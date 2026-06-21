from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blend_keyk_tail_followthrough_addon_matrix as follow_addon
import blend_keyk_tail_followthrough_exit_matrix as follow_exit
import blend_keyk_tail_regime_filter_matrix as regime_filter
import blend_keyk_tail_score_bin_exit_matrix as scorebin


HORIZONS = (30, 60, 120)
THRESHOLDS = (0.10, 0.20, 0.30, 0.50)
BINS = (-np.inf, 0.0, 0.10, 0.20, 0.30, 0.50, np.inf)
BIN_LABELS = ("<=0%", "0-10%", "10-20%", "20-30%", "30-50%", "50%+")
BASELINES = ("signal_close", "hold_low_2d")


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    selected = _selected_scorebin_rows(args)
    enriched = regime_filter._attach_regime(selected, regime_filter._read_indexes(Path(args.data_root)))
    variants = _variant_rows(enriched, args.regime_rule)
    variants.update(_addon_variant_rows(enriched, args))
    detail = _event_detail(variants, Path(args.data_root), args.adjust)
    stats = _event_stats(detail)
    distribution = _distribution(detail)
    percentiles = _percentiles(detail)
    comparison = _comparison(stats, Path(args.baseline_stats))
    _write_csv(out_dir / "event_gain_detail.csv", detail)
    _write_csv(out_dir / "event_stats.csv", stats)
    _write_csv(out_dir / "max_gain_distribution.csv", distribution)
    _write_csv(out_dir / "max_gain_percentiles.csv", percentiles)
    _write_csv(out_dir / "comparison_vs_big_bullish.csv", comparison)
    _write_summary(out_dir, args, variants, stats, comparison)
    print(json.dumps({"out_dir": str(out_dir), "events": len(detail)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Forward max-gain stats for latest KeyK tail candidates.")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--baseline-stats", default="artifacts/research/big_bullish_entry_timing_matrix/event_stats.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/research/keyk_tail_scorebin_forward_gain_stats")
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--scorebin-rule", default="le24_time60_else_time120")
    p.add_argument("--regime-rule", default="zz500_ret60_ge0")
    p.add_argument("--addon-rules", default="10:0.03")
    return p.parse_args()


def _selected_scorebin_rows(args: argparse.Namespace) -> list[dict[str, Any]]:
    trades = scorebin._read_tail_trades(Path(args.tail_trades), scorebin.TAIL_VARIANTS)
    scored = scorebin._attach_scores(trades, Path(args.scores), args.score_lte)
    grouped = scorebin._group_by_event(scored)
    return scorebin._selected_trades(grouped, args.scorebin_rule)


def _variant_rows(rows: list[dict[str, Any]], regime_rule: str) -> dict[str, list[dict[str, Any]]]:
    tokens = dict(regime_filter.RULES)[regime_rule]
    passing = [row for row in rows if regime_filter._passes(row, tokens)]
    failing = [row for row in rows if not regime_filter._passes(row, tokens)]
    return {
        "latest_scorebin_all": rows,
        f"latest_scorebin_{regime_rule}": passing,
        f"latest_scorebin_not_{regime_rule}": failing,
    }


def _addon_variant_rows(rows: list[dict[str, Any]], args: argparse.Namespace) -> dict[str, list[dict[str, Any]]]:
    prices = follow_exit._load_prices(Path(args.data_root), args.adjust, rows)
    sets = follow_addon._trade_sets(rows, prices, follow_exit._rules(args.addon_rules))
    return {f"ftadd_{name}_addon_entry": trades for name, trades in sets.items()}


def _event_detail(variants: dict[str, list[dict[str, Any]]], data_root: Path, adjust: str) -> pd.DataFrame:
    cache: dict[str, pd.DataFrame] = {}
    rows: list[dict[str, Any]] = []
    for variant, trades in variants.items():
        for trade in trades:
            df = _kline(data_root, adjust, trade["code"], cache)
            idx = _date_index(df, trade["buy_date"])
            if idx is None:
                continue
            rows.append(_event_row(df, trade, idx, variant))
    return pd.DataFrame(rows).sort_values(["variant", "buy_date", "code"]).reset_index(drop=True)


def _kline(data_root: Path, adjust: str, code: str, cache: dict[str, pd.DataFrame]) -> pd.DataFrame:
    if code not in cache:
        path = data_root / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
        df = pd.read_csv(path, dtype={"date": str}, encoding="utf-8-sig")
        df["date"] = pd.to_datetime(df["date"])
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        cache[code] = df.sort_values("date").reset_index(drop=True)
    return cache[code]


def _date_index(df: pd.DataFrame, day: str) -> int | None:
    matches = df.index[df["date"].eq(pd.Timestamp(day))]
    return int(matches[0]) if len(matches) else None


def _event_row(df: pd.DataFrame, trade: dict[str, Any], entry_idx: int, variant: str) -> dict[str, Any]:
    entry = df.iloc[entry_idx]
    buy_price = float(trade["buy_price"])
    row: dict[str, Any] = {
        "variant": variant,
        "code": trade["code"],
        "signal_date": trade["buy_signal_date"],
        "buy_date": trade["buy_date"],
        "buy_price": buy_price,
        "chosen_exit_variant": trade["variant"],
        "chosen_exit_return": float(trade["return"]),
        "score": float(trade["score"]),
        "sh000905_ret60": float(trade.get("sh000905_ret60", np.nan)),
        "entry_close": float(entry["close"]),
    }
    for horizon in HORIZONS:
        future = df.iloc[entry_idx + 1 : entry_idx + 1 + horizon]
        row[f"valid_{horizon}d"] = len(future) >= horizon
        if len(future) < horizon:
            row[f"max_gain_{horizon}d"] = np.nan
            row[f"days_to_max_{horizon}d"] = np.nan
            continue
        highs = future["high"].to_numpy(dtype=float)
        row[f"max_gain_{horizon}d"] = float(np.nanmax(highs) / buy_price - 1.0)
        row[f"days_to_max_{horizon}d"] = int(np.nanargmax(highs) + 1)
    return row


def _event_stats(detail: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant, subset in detail.groupby("variant", sort=False):
        for horizon in HORIZONS:
            valid = subset[subset[f"valid_{horizon}d"].astype(bool)]
            gains = valid[f"max_gain_{horizon}d"].astype(float)
            row = {"variant": variant, "horizon_days": horizon, "n": int(len(valid))}
            for threshold in THRESHOLDS:
                row[f"hit_{int(threshold * 100)}pct"] = _rate(gains >= threshold)
            row.update({
                "mean_max_gain": _mean(gains),
                "median_max_gain": _median(gains),
                "no_gain_rate": _rate(gains <= 0),
                "mean_days_to_max": _mean(valid[f"days_to_max_{horizon}d"].astype(float)),
                "median_days_to_max": _median(valid[f"days_to_max_{horizon}d"].astype(float)),
            })
            rows.append(row)
    return pd.DataFrame(rows)


def _distribution(detail: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant, subset in detail.groupby("variant", sort=False):
        for horizon in HORIZONS:
            gains = subset[f"max_gain_{horizon}d"].dropna().astype(float)
            counts = pd.cut(gains, bins=BINS, labels=BIN_LABELS, right=True).value_counts(sort=False)
            for label in BIN_LABELS:
                count = int(counts.get(label, 0))
                rows.append({"variant": variant, "horizon_days": horizon, "bucket": label, "count": count, "pct": round(count / len(gains), 6) if len(gains) else np.nan})
    return pd.DataFrame(rows)


def _percentiles(detail: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant, subset in detail.groupby("variant", sort=False):
        for horizon in HORIZONS:
            gains = subset[f"max_gain_{horizon}d"].dropna().astype(float)
            row = {"variant": variant, "horizon_days": horizon, "n": int(len(gains))}
            for q in (0, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 1.0):
                row["max" if q == 1.0 else f"p{int(q * 100)}"] = round(float(gains.quantile(q)), 6) if len(gains) else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def _comparison(stats: pd.DataFrame, baseline_path: Path) -> pd.DataFrame:
    frames = [stats]
    if baseline_path.exists():
        baseline = pd.read_csv(baseline_path, encoding="utf-8-sig")
        frames.insert(0, baseline[baseline["variant"].isin(BASELINES)])
    combined = pd.concat(frames, ignore_index=True)
    return combined.sort_values(["horizon_days", "variant"]).reset_index(drop=True)


def _write_csv(path: Path, df: pd.DataFrame) -> None:
    df.to_csv(path, index=False, encoding="utf-8-sig")


def _write_summary(out_dir: Path, args: argparse.Namespace, variants, stats: pd.DataFrame, comparison: pd.DataFrame) -> None:
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "variant_events": {k: len(v) for k, v in variants.items()}, "stats": stats.to_dict(orient="records")}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    focus = comparison[comparison["horizon_days"].eq(120)].copy()
    lines = ["# KeyK Tail Scorebin Forward Gain Stats", "", "## 120D Comparison", ""]
    lines.extend(focus.to_markdown(index=False).splitlines())
    lines.extend(["", "## Files", "", "- event_gain_detail.csv", "- event_stats.csv", "- max_gain_distribution.csv", "- max_gain_percentiles.csv", "- comparison_vs_big_bullish.csv"])
    (out_dir / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _rate(mask: pd.Series) -> float:
    return round(float(mask.mean()), 6) if len(mask) else np.nan


def _mean(series: pd.Series) -> float:
    return round(float(series.mean()), 6) if len(series) else np.nan


def _median(series: pd.Series) -> float:
    return round(float(series.median()), 6) if len(series) else np.nan


if __name__ == "__main__":
    raise SystemExit(main())
