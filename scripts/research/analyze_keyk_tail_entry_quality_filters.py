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


HORIZONS = (30, 60, 120)
RULES: tuple[tuple[str, dict[str, tuple[str, float]]], ...] = (
    ("all", {}),
    ("score_lte28", {"score": ("<=", 28)}),
    ("score_lte24", {"score": ("<=", 24)}),
    ("raw_gte2", {"raw_count": (">=", 2)}),
    ("amount_lte33", {"amount_billion": ("<=", 3.3)}),
    ("amount_lte20", {"amount_billion": ("<=", 2.0)}),
    ("volratio_lte5", {"volume_ratio20": ("<=", 5.0)}),
    ("ret20_lte20", {"ret20": ("<=", 0.20)}),
    ("entry_gap_lte3", {"entry_gap": ("<=", 0.03)}),
    ("hs300_ret60_ge0", {"sh000300_ret60": (">=", 0)}),
    ("zz500_ret60_ge0", {"sh000905_ret60": (">=", 0)}),
    ("combo_score28_gap3", {"score": ("<=", 28), "entry_gap": ("<=", 0.03)}),
    ("combo_score28_amount33", {"score": ("<=", 28), "amount_billion": ("<=", 3.3)}),
    ("combo_lowheat", {"volume_ratio20": ("<=", 5.0), "ret20": ("<=", 0.20), "entry_gap": ("<=", 0.03)}),
)


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    detail = pd.read_csv(args.detail, encoding="utf-8-sig")
    detail = detail[detail["variant"].eq(args.variant)].copy()
    enriched = _enrich(detail, Path(args.scores), Path(args.data_root), args.adjust)
    summary = _summary(enriched)
    delta = _delta_vs_all(summary)
    enriched.to_csv(out_dir / "enriched_events.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(out_dir / "filter_summary.csv", index=False, encoding="utf-8-sig")
    delta.to_csv(out_dir / "delta_vs_all.csv", index=False, encoding="utf-8-sig")
    _write_readme(out_dir / "README.md", summary, delta)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "events": len(enriched)}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out_dir": str(out_dir), "events": len(enriched)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Entry-quality filters for KeyK cond-guard forward-gain events.")
    p.add_argument("--detail", default="artifacts/research/latest_cond_guard_forward_gain_recheck/event_gain_detail.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--variant", default="cond_amount_ge5_combo")
    p.add_argument("--output", default="artifacts/research/keyk_tail_entry_quality_filters")
    return p.parse_args()


def _enrich(detail: pd.DataFrame, score_path: Path, data_root: Path, adjust: str) -> pd.DataFrame:
    scores = _score_map(score_path)
    indexes = {code: regime._read_index(data_root / "index" / f"{code}.csv") for code in regime.INDEX_CODES}
    cache: dict[str, pd.DataFrame] = {}
    rows = []
    for row in detail.to_dict("records"):
        out = dict(row)
        signal_date = str(out.get("buy_signal_date") or out.get("signal_date"))
        out.update(scores.get((str(out["code"]).zfill(6), signal_date), {}))
        out.update(_stock_features(data_root, adjust, str(out["code"]).zfill(6), signal_date, str(out["buy_date"]), float(out["buy_price"]), cache))
        for code, df in indexes.items():
            state = regime._state_at(df, pd.Timestamp(signal_date))
            out[f"{code}_ret60"] = state.ret60
            out[f"{code}_above_ma60"] = state.above_ma60
        rows.append(out)
    return pd.DataFrame(rows)


def _score_map(path: Path) -> dict[tuple[str, str], dict[str, float]]:
    df = pd.read_csv(path, dtype={"code": str}, encoding="utf-8-sig")
    return {(row.code.zfill(6), str(row.date)): {"score": float(row.score), "raw_count": float(row.raw_count)} for row in df.itertuples()}


def _stock_features(data_root: Path, adjust: str, code: str, signal_date: str, buy_date: str, buy_price: float, cache: dict[str, pd.DataFrame]) -> dict[str, float]:
    df = _kline(data_root, adjust, code, cache)
    signal_idx = _date_index(df, signal_date)
    buy_idx = _date_index(df, buy_date)
    if signal_idx is None:
        return {}
    cur = df.iloc[signal_idx]
    prev = df.iloc[signal_idx - 1] if signal_idx > 0 else cur
    vol20 = float(df.iloc[max(0, signal_idx - 20):signal_idx]["volume"].mean())
    ma60 = float(df.iloc[: signal_idx + 1]["close"].tail(60).mean())
    ret20_base = float(df.iloc[max(0, signal_idx - 20)]["close"])
    return {
        "signal_pct_chg": float(cur["close"] / prev["close"] - 1.0) if signal_idx > 0 else 0.0,
        "signal_range_pct": float(cur["high"] / cur["low"] - 1.0),
        "volume_ratio20": float(cur["volume"] / vol20) if vol20 else np.nan,
        "amount_billion": float(cur.get("amount", np.nan)) / 1e8,
        "turnover_rate": float(cur.get("turnover_rate", np.nan)),
        "ret20": float(cur["close"] / ret20_base - 1.0) if ret20_base else np.nan,
        "close_ma60_ratio": float(cur["close"] / ma60 - 1.0) if ma60 else np.nan,
        "entry_gap": float(buy_price / cur["close"] - 1.0) if float(cur["close"]) else np.nan,
        "signal_to_buy_days": float((buy_idx or signal_idx) - signal_idx),
    }


def _kline(data_root: Path, adjust: str, code: str, cache: dict[str, pd.DataFrame]) -> pd.DataFrame:
    if code not in cache:
        path = data_root / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
        df = pd.read_csv(path, dtype={"date": str}, encoding="utf-8-sig")
        df["date"] = pd.to_datetime(df["date"])
        for col in ("open", "high", "low", "close", "volume", "amount", "turnover_rate"):
            if col in df:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        cache[code] = df.sort_values("date").reset_index(drop=True)
    return cache[code]


def _date_index(df: pd.DataFrame, day: str) -> int | None:
    matches = df.index[df["date"].eq(pd.Timestamp(day))]
    return int(matches[0]) if len(matches) else None


def _summary(events: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for horizon in HORIZONS:
        total_valid = int(events[f"valid_{horizon}d"].astype(bool).sum())
        for rule, spec in RULES:
            subset = events[events.apply(lambda row: _passes(row, spec), axis=1)]
            gains = pd.to_numeric(subset.loc[subset[f"valid_{horizon}d"].astype(bool), f"max_gain_{horizon}d"], errors="coerce").dropna()
            rows.append(_summary_row(rule, spec, horizon, total_valid, gains))
    return pd.DataFrame(rows).sort_values(["horizon_days", "mean_max_gain", "no_gain_rate"], ascending=[True, False, True])


def _summary_row(rule: str, spec: dict[str, tuple[str, float]], horizon: int, total_events: int, gains: pd.Series) -> dict[str, Any]:
    p10 = float(gains.quantile(0.10)) if len(gains) else np.nan
    p90 = float(gains.quantile(0.90)) if len(gains) else np.nan
    return {
        "rule": rule, "horizon_days": horizon, "n": int(len(gains)), "kept_share": _safe(len(gains), total_events),
        "hit_20pct": _rate(gains >= 0.20), "hit_30pct": _rate(gains >= 0.30), "hit_50pct": _rate(gains >= 0.50),
        "no_gain_rate": _rate(gains <= 0), "mean_max_gain": _mean(gains), "median_max_gain": _median(gains),
        "p10": p10, "p90": p90, "p90_to_left_tail": p90 / abs(p10) if len(gains) and p10 < 0 else 999.0,
        "spec": ";".join(f"{key}{op}{value}" for key, (op, value) in spec.items()),
    }


def _passes(row: pd.Series | dict[str, Any], spec: dict[str, tuple[str, float]]) -> bool:
    for key, (op, value) in spec.items():
        observed = row.get(key, np.nan)
        if pd.isna(observed):
            return False
        if op == "<=" and not float(observed) <= value:
            return False
        if op == ">=" and not float(observed) >= value:
            return False
    return True


def _delta_vs_all(summary: pd.DataFrame) -> pd.DataFrame:
    base = summary[summary["rule"].eq("all")].set_index("horizon_days")
    rows = []
    for row in summary[~summary["rule"].eq("all")].to_dict("records"):
        b = base.loc[row["horizon_days"]]
        rows.append({**row, "delta_hit_50pct": row["hit_50pct"] - b["hit_50pct"], "delta_no_gain_rate": row["no_gain_rate"] - b["no_gain_rate"], "delta_mean_max_gain": row["mean_max_gain"] - b["mean_max_gain"]})
    return pd.DataFrame(rows)


def _write_readme(path: Path, summary: pd.DataFrame, delta: pd.DataFrame) -> None:
    focus = delta[delta["horizon_days"].eq(120) & delta["kept_share"].ge(0.35)].sort_values(["delta_mean_max_gain", "delta_no_gain_rate"], ascending=[False, True])
    lines = ["# KeyK Tail Entry Quality Filters", "", "## 120D Candidates (kept >= 35%)", ""]
    cols = ["rule", "n", "kept_share", "hit_30pct", "hit_50pct", "no_gain_rate", "mean_max_gain", "median_max_gain", "delta_hit_50pct", "delta_no_gain_rate", "delta_mean_max_gain", "spec"]
    lines.extend(focus[cols].head(12).to_markdown(index=False).splitlines())
    lines.extend(["", "## All Baseline", ""])
    lines.extend(summary[summary["rule"].eq("all")].to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _rate(mask: pd.Series) -> float:
    return float(mask.mean()) if len(mask) else np.nan


def _mean(series: pd.Series) -> float:
    return float(series.mean()) if len(series) else np.nan


def _median(series: pd.Series) -> float:
    return float(series.median()) if len(series) else np.nan


def _safe(num: float, den: float) -> float:
    return float(num / den) if den else np.nan


if __name__ == "__main__":
    raise SystemExit(main())
