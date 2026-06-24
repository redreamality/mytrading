from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


INDEX_CODES = ("sh000300", "sh000905", "sz399006")
RULES = (
    ("none", ()),
    ("hs300_ret60_ge_m15", ("sh000300_ret60_ge_m15",)),
    ("cyb120_le30", ("sz399006_ret120_le30",)),
    ("zz500_ret60_le8", ("sh000905_ret60_le8",)),
    ("cyb60_le10", ("sz399006_ret60_le10",)),
    ("cyb60_le10_hs300120_ge_m10", ("sz399006_ret60_le10", "sh000300_ret120_ge_m10")),
    ("hs300_above_ma60", ("sh000300_above_ma60",)),
    ("zz500_above_ma60", ("sh000905_above_ma60",)),
    ("cyb_above_ma60", ("sz399006_above_ma60",)),
    ("hs300_zz500_above_ma60", ("sh000300_above_ma60", "sh000905_above_ma60")),
    ("hs300_ret60_ge0", ("sh000300_ret60_ge0",)),
    ("zz500_ret60_ge0", ("sh000905_ret60_ge0",)),
    ("cyb_ret60_ge0", ("sz399006_ret60_ge0",)),
    ("hs300_zz500_ret60_ge0", ("sh000300_ret60_ge0", "sh000905_ret60_ge0")),
    ("hs300_ma60_and_ret60", ("sh000300_above_ma60", "sh000300_ret60_ge0")),
    ("zz500_ma60_and_ret60", ("sh000905_above_ma60", "sh000905_ret60_ge0")),
)


@dataclass(frozen=True)
class IndexState:
    ret20: float
    ret60: float
    ret120: float
    above_ma60: bool
    above_ma120: bool
    ma60_slope20: float


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = _read_strategy_rows(Path(args.summary), args.strategy)
    index_data = {code: _read_index(Path(args.data_root) / "index" / f"{code}.csv") for code in INDEX_CODES}
    enriched = [_enrich(row, index_data) for row in rows]
    summary = [_rule_summary(name, tokens, enriched) for name, tokens in RULES]
    _write_outputs(out_dir, enriched, summary, args)
    print(json.dumps({"out_dir": str(out_dir), "rules": len(summary)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze regime filters for key_k + big_bullish sleeve windows.")
    parser.add_argument("--summary", default="artifacts/backtest/keyk_big_bullish_sleeve_walkforward_2020_2026/summary.csv")
    parser.add_argument("--strategy", default="key_k_plus_big_bullish_30pct")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--output", default="artifacts/backtest/keyk_big_bullish_sleeve_regime_diagnosis")
    return parser.parse_args()


def _read_strategy_rows(path: Path, strategy: str) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [
            {**row, "total_return": float(row["total_return"]), "max_drawdown": float(row["max_drawdown"])}
            for row in csv.DictReader(f)
            if row["strategy"] == strategy
        ]


def _read_index(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["date", "close"]).sort_values("date").reset_index(drop=True)


def _enrich(row: dict[str, Any], index_data: dict[str, pd.DataFrame]) -> dict[str, Any]:
    start = pd.Timestamp(row["start"])
    out = dict(row)
    for code, df in index_data.items():
        state = _state_at(df, start)
        out[f"{code}_ret20"] = state.ret20
        out[f"{code}_ret60"] = state.ret60
        out[f"{code}_ret120"] = state.ret120
        out[f"{code}_above_ma60"] = state.above_ma60
        out[f"{code}_above_ma120"] = state.above_ma120
        out[f"{code}_ma60_slope20"] = state.ma60_slope20
        out[f"{code}_ret60_ge0"] = state.ret60 >= 0
        out[f"{code}_ret60_ge_m15"] = state.ret60 >= -0.15
        out[f"{code}_ret60_le8"] = state.ret60 <= 0.08
        out[f"{code}_ret60_le10"] = state.ret60 <= 0.10
        out[f"{code}_ret120_ge_m10"] = state.ret120 >= -0.10
        out[f"{code}_ret120_le30"] = state.ret120 <= 0.30
    return out


def _state_at(df: pd.DataFrame, day: pd.Timestamp) -> IndexState:
    prior = df[df["date"] < day].reset_index(drop=True)
    if prior.empty:
        prior = df[df["date"] <= day].reset_index(drop=True)
    idx = len(prior) - 1
    close = prior["close"].astype(float)
    ma60 = close.rolling(60, min_periods=40).mean()
    ma120 = close.rolling(120, min_periods=80).mean()
    current = float(close.iloc[idx])
    return IndexState(
        ret20=_ret(close, idx, 20),
        ret60=_ret(close, idx, 60),
        ret120=_ret(close, idx, 120),
        above_ma60=bool(current >= float(ma60.iloc[idx])) if pd.notna(ma60.iloc[idx]) else False,
        above_ma120=bool(current >= float(ma120.iloc[idx])) if pd.notna(ma120.iloc[idx]) else False,
        ma60_slope20=_ret(ma60.dropna().reset_index(drop=True), len(ma60.dropna()) - 1, 20),
    )


def _ret(series: pd.Series, idx: int, lookback: int) -> float:
    if idx < lookback or idx < 0:
        return float("nan")
    base = float(series.iloc[idx - lookback])
    return float(series.iloc[idx]) / base - 1.0 if base else float("nan")


def _rule_summary(name: str, tokens: tuple[str, ...], rows: list[dict[str, Any]]) -> dict[str, Any]:
    active = [row for row in rows if _passes(row, tokens)]
    skipped = [row for row in rows if row not in active]
    returns = [float(row["total_return"]) for row in active] + [0.0] * len(skipped)
    active_losses = [row for row in active if float(row["total_return"]) <= 0]
    skipped_losses = [row for row in skipped if float(row["total_return"]) <= 0]
    skipped_wins = [row for row in skipped if float(row["total_return"]) > 0]
    return {
        "rule": name,
        "active_windows": len(active),
        "total_windows": len(rows),
        "positive_windows": sum(ret > 0 for ret in returns),
        "avg_return_with_cash": sum(returns) / len(returns),
        "worst_return_with_cash": min(returns),
        "worst_drawdown_active": max([float(row["max_drawdown"]) for row in active] or [0.0]),
        "active_losses": len(active_losses),
        "skipped_losses": len(skipped_losses),
        "skipped_wins": len(skipped_wins),
    }


def _passes(row: dict[str, Any], tokens: tuple[str, ...]) -> bool:
    return all(bool(row[token]) for token in tokens)


def _write_outputs(out_dir: Path, enriched: list[dict[str, Any]], summary: list[dict[str, Any]], args) -> None:
    _write_csv(out_dir / "window_features.csv", enriched)
    _write_csv(out_dir / "filter_summary.csv", summary)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "rules": summary}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", summary)


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# KeyK Big Bullish Sleeve Regime Diagnosis", "", "| rule | active | win+ | ret(cash) | worst(cash) | dd | active losses | skipped losses | skipped wins |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in sorted(rows, key=lambda item: (item["positive_windows"], item["avg_return_with_cash"], -item["active_losses"]), reverse=True):
        lines.append(f"| {row['rule']} | {row['active_windows']}/{row['total_windows']} | {row['positive_windows']}/{row['total_windows']} | {row['avg_return_with_cash']:.2%} | {row['worst_return_with_cash']:.2%} | {row['worst_drawdown_active']:.2%} | {row['active_losses']} | {row['skipped_losses']} | {row['skipped_wins']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
