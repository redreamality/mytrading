from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "artifacts/research/big_bullish_audit_hfq_gain_stats/event_gain_detail.csv"
KLINE_DIR = ROOT / "data/kline/cn-equity/day/hfq"
OUT_DIR = ROOT / "artifacts/research/big_bullish_entry_timing_matrix"
HORIZONS = [30, 60, 120]
THRESHOLDS = [0.10, 0.20, 0.30, 0.50]
BINS = [-np.inf, 0.0, 0.10, 0.20, 0.30, 0.50, np.inf]
BIN_LABELS = ["<=0%", "0-10%", "10-20%", "20-30%", "30-50%", "50%+"]
VARIANTS = [
    {"name": "signal_close", "delay": 0},
    {"name": "hold_low_1d", "delay": 1, "low_buffer": 0.98},
    {"name": "hold_low_2d", "delay": 2, "low_buffer": 0.98},
    {"name": "hold_low_3d", "delay": 3, "low_buffer": 0.98},
    {"name": "hold_low_3d_contract", "delay": 3, "low_buffer": 0.98, "volume_max_ratio": 0.90},
    {"name": "hold_low_3d_reclaim", "delay": 3, "low_buffer": 0.98, "require_reclaim_close": True},
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    source = pd.read_csv(SOURCE, dtype={"code": str})
    rows: list[dict[str, object]] = []
    kline_cache: dict[str, pd.DataFrame] = {}
    for event in source.itertuples(index=False):
        df = _kline(str(event.code), kline_cache)
        if df.empty:
            continue
        idx = _event_index(df, str(event.event_date))
        if idx is None:
            continue
        for variant in VARIANTS:
            entry_idx = _entry_index(df, idx, variant)
            if entry_idx is not None:
                rows.append(_event_row(df, event, idx, entry_idx, str(variant["name"])))

    detail = pd.DataFrame(rows).sort_values(["variant", "entry_date", "code"]).reset_index(drop=True)
    detail.to_csv(OUT_DIR / "event_gain_detail.csv", index=False, encoding="utf-8-sig")
    event_stats = _event_stats(detail)
    event_stats.to_csv(OUT_DIR / "event_stats.csv", index=False, encoding="utf-8-sig")
    _distribution(detail).to_csv(OUT_DIR / "max_gain_distribution.csv", index=False, encoding="utf-8-sig")
    _percentiles(detail).to_csv(OUT_DIR / "max_gain_percentiles.csv", index=False, encoding="utf-8-sig")
    _write_summary(detail, event_stats, len(source))
    _write_readme(event_stats)
    print(json.dumps({"events": len(detail), "out_dir": str(OUT_DIR)}, ensure_ascii=False, indent=2))


def _kline(code: str, cache: dict[str, pd.DataFrame]) -> pd.DataFrame:
    if code in cache:
        return cache[code]
    path = KLINE_DIR / f"{code}.csv"
    if not path.exists():
        cache[code] = pd.DataFrame()
        return cache[code]
    df = pd.read_csv(path, dtype={"date": str}, encoding="utf-8-sig")
    df["date"] = pd.to_datetime(df["date"])
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    cache[code] = df.sort_values("date").reset_index(drop=True)
    return cache[code]


def _event_index(df: pd.DataFrame, event_date: str) -> int | None:
    day = pd.Timestamp(event_date)
    matches = df.index[df["date"].eq(day)]
    return int(matches[0]) if len(matches) else None


def _entry_index(df: pd.DataFrame, idx: int, variant: dict[str, object]) -> int | None:
    delay = int(variant["delay"])
    entry_idx = idx + delay
    if entry_idx >= len(df):
        return None
    if delay == 0:
        return entry_idx
    confirm = df.iloc[idx + 1 : entry_idx + 1]
    signal = df.iloc[idx]
    low_buffer = float(variant.get("low_buffer", 0.0))
    if low_buffer and float(confirm["low"].min()) < float(signal["low"]) * low_buffer:
        return None
    volume_ratio = variant.get("volume_max_ratio")
    if volume_ratio is not None and float(confirm["volume"].max()) > float(signal["volume"]) * float(volume_ratio):
        return None
    if variant.get("require_reclaim_close") and float(confirm["close"].iloc[-1]) < float(signal["close"]):
        return None
    return entry_idx


def _event_row(df: pd.DataFrame, event, signal_idx: int, entry_idx: int, variant: str) -> dict[str, object]:
    signal = df.iloc[signal_idx]
    entry = df.iloc[entry_idx]
    row: dict[str, object] = {
        "variant": variant,
        "code": str(event.code),
        "year": int(pd.Timestamp(entry["date"]).year),
        "signal_date": str(event.event_date),
        "entry_date": pd.Timestamp(entry["date"]).date().isoformat(),
        "entry_delay": int(entry_idx - signal_idx),
        "signal_close": float(signal["close"]),
        "entry_close": float(entry["close"]),
        "signal_to_entry_return": float(entry["close"] / signal["close"] - 1.0),
    }
    for horizon in HORIZONS:
        future = df.iloc[entry_idx + 1 : entry_idx + 1 + horizon]
        row[f"valid_{horizon}d"] = bool(len(future))
        if future.empty:
            row[f"max_gain_{horizon}d"] = np.nan
            row[f"days_to_max_{horizon}d"] = np.nan
            continue
        highs = future["high"].to_numpy(dtype=float)
        row[f"max_gain_{horizon}d"] = float(np.nanmax(highs) / entry["close"] - 1.0)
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
                "mean_max_gain": round(float(gains.mean()), 6),
                "median_max_gain": round(float(gains.median()), 6),
                "no_gain_rate": _rate(gains <= 0),
                "mean_days_to_max": round(float(valid[f"days_to_max_{horizon}d"].mean()), 3),
                "median_days_to_max": round(float(valid[f"days_to_max_{horizon}d"].median()), 3),
                "mean_signal_to_entry_return": round(float(valid["signal_to_entry_return"].mean()), 6),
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
                rows.append({"variant": variant, "horizon_days": horizon, "bucket": label, "count": int(counts.get(label, 0)), "pct": round(int(counts.get(label, 0)) / len(gains), 6) if len(gains) else np.nan})
    return pd.DataFrame(rows)


def _percentiles(detail: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant, subset in detail.groupby("variant", sort=False):
        for horizon in HORIZONS:
            gains = subset[f"max_gain_{horizon}d"].dropna().astype(float)
            row = {"variant": variant, "horizon_days": horizon, "n": int(len(gains))}
            for q in [0, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 1.0]:
                row["max" if q == 1.0 else f"p{int(q * 100)}"] = round(float(gains.quantile(q)), 6) if len(gains) else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def _write_summary(detail: pd.DataFrame, event_stats: pd.DataFrame, source_count: int) -> None:
    payload = {"source_events": source_count, "variants": VARIANTS, "entry_events": detail.groupby("variant").size().to_dict(), "event_stats": event_stats.to_dict(orient="records")}
    (OUT_DIR / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_readme(event_stats: pd.DataFrame) -> None:
    signal = event_stats[(event_stats["variant"] == "signal_close") & (event_stats["horizon_days"] == 120)].iloc[0]
    hold2 = event_stats[(event_stats["variant"] == "hold_low_2d") & (event_stats["horizon_days"] == 120)].iloc[0]
    reclaim = event_stats[(event_stats["variant"] == "hold_low_3d_reclaim") & (event_stats["horizon_days"] == 120)].iloc[0]
    lines = ["# Big Bullish Entry Timing Matrix", "", "基于 audit 默认暴力K事件，比较信号日直接入场与等待 1-3 日承接确认后的收益分布。", "", "## Takeaways", ""]
    lines.append(f"- 事件级最稳：hold_low_2d，120D <=0% 从 {signal['no_gain_rate']:.1%} 降到 {hold2['no_gain_rate']:.1%}，50%+ 从 {signal['hit_50pct']:.1%} 升到 {hold2['hit_50pct']:.1%}。")
    lines.append(f"- 进攻变体：hold_low_3d_reclaim，120D 50%+ 为 {reclaim['hit_50pct']:.1%}，但样本更少且入场更贵。")
    lines.extend(["", "## Event Stats", ""])
    lines.extend(event_stats.to_markdown(index=False).splitlines())
    lines.append("")
    (OUT_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")


def _rate(mask: pd.Series) -> float:
    return round(float(mask.mean()), 6) if len(mask) else np.nan


if __name__ == "__main__":
    main()
