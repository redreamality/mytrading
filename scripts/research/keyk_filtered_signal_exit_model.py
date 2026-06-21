from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ExitSpec:
    name: str
    max_days: int
    stop_loss: float | None = None
    take_profit: float | None = None
    trail_activate: float | None = None
    trail_drawdown: float | None = None


DEFAULT_SPECS = (
    "time30,time60,time120,stop5_time60,stop5_time120,tp20_stop5_time60,"
    "tp30_stop5_time120,tp50_stop8_time120,trail20dd10_stop5_time120,trail30dd12_stop5_time120"
)


def filtered_signal_entries(entries: pd.DataFrame) -> pd.DataFrame:
    signal = entries[entries["variant"].eq("key_entry_signal")].copy()
    kept = _keys(entries[entries["variant"].eq("key_entry_reclaim2")])
    return signal[~signal.apply(lambda r: (str(r["code"]), str(r["signal_date"])) in kept, axis=1)].copy()


def parse_specs(raw: str) -> list[ExitSpec]:
    specs = []
    for item in [v.strip() for v in raw.split(",") if v.strip()]:
        cfg: dict[str, Any] = {"name": item}
        for part in item.split("_"):
            if part.startswith("time"):
                cfg["max_days"] = int(part[4:])
            elif part.startswith("stop"):
                cfg["stop_loss"] = int(part[4:]) / 100
            elif part.startswith("tp"):
                cfg["take_profit"] = int(part[2:]) / 100
            elif part.startswith("trail"):
                activate, drawdown = part[5:].split("dd", 1)
                cfg["trail_activate"] = int(activate) / 100
                cfg["trail_drawdown"] = int(drawdown) / 100
        if "max_days" not in cfg:
            raise ValueError(f"exit spec needs timeN: {item}")
        specs.append(ExitSpec(**cfg))
    return specs


def simulate_matrix(entries: pd.DataFrame, data, days, specs: list[ExitSpec]) -> list[dict[str, Any]]:
    next_day = {days[i]: days[i + 1] for i in range(len(days) - 1)}
    rows = []
    for entry in entries.itertuples():
        signal_day = pd.Timestamp(entry.signal_date).date()
        buy_day = next_day.get(signal_day)
        df = data.get(str(entry.code).zfill(6))
        if df is None or buy_day is None:
            continue
        idx = index_of(df, buy_day)
        if idx is None:
            continue
        for spec in specs:
            trade = simulate_trade(df, idx, spec)
            if trade:
                rows.append({
                    **trade,
                    "variant": spec.name,
                    "code": str(entry.code).zfill(6),
                    "buy_signal_date": str(entry.signal_date),
                    "buy_year": pd.Timestamp(trade["buy_date"]).year,
                })
    return rows


def index_of(df: pd.DataFrame, day) -> int | None:
    dates = pd.to_datetime(df["date"]).dt.date.to_numpy()
    matches = np.flatnonzero(dates == day)
    return int(matches[0]) if len(matches) else None


def simulate_trade(df: pd.DataFrame, buy_idx: int, spec: ExitSpec) -> dict[str, Any] | None:
    sell_idx = buy_idx + spec.max_days - 1
    if sell_idx >= len(df):
        return None
    buy = df.iloc[buy_idx]
    entry = float(buy["open"])
    high_watermark = entry
    fixed_stop = entry * (1 - spec.stop_loss) if spec.stop_loss is not None else None
    sell_price = float(df.iloc[sell_idx]["close"])
    reason = "time_exit"
    actual_sell_idx = sell_idx
    for idx in range(buy_idx, sell_idx + 1):
        bar = df.iloc[idx]
        dynamic_stop = _dynamic_stop(entry, high_watermark, fixed_stop, spec)
        if dynamic_stop is not None and float(bar["low"]) <= dynamic_stop:
            sell_price, reason, actual_sell_idx = dynamic_stop, _stop_reason(dynamic_stop, fixed_stop), idx
            break
        target = entry * (1 + spec.take_profit) if spec.take_profit is not None else None
        if target is not None and float(bar["high"]) >= target:
            sell_price, reason, actual_sell_idx = target, "take_profit", idx
            break
        high_watermark = max(high_watermark, float(bar["high"]))
    sell = df.iloc[actual_sell_idx]
    ret = sell_price / entry - 1
    return {
        "buy_date": str(pd.Timestamp(buy["date"]).date()),
        "buy_price": entry,
        "sell_date": str(pd.Timestamp(sell["date"]).date()),
        "sell_price": sell_price,
        "return": ret,
        "holding_days": actual_sell_idx - buy_idx + 1,
        "reason_key": reason,
        "exit_reason": reason,
        "shares": 100,
    }


def summary_rows(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for variant, group in pd.DataFrame(trades).groupby("variant", sort=True):
        returns = group["return"].astype(float)
        wins, losses = returns[returns > 0], returns[returns < 0]
        gross_loss = abs(float(losses.sum()))
        avg_loss = abs(float(losses.mean())) if len(losses) else 0.0
        rows.append({
            "variant": variant,
            "trades": int(len(returns)),
            "avg_return": float(returns.mean()),
            "median_return": float(returns.median()),
            "win_rate": float((returns > 0).mean()),
            "profit_factor": float(wins.sum()) / gross_loss if gross_loss else (999.0 if len(wins) else 0.0),
            "payoff_ratio": float(wins.mean()) / avg_loss if avg_loss else (999.0 if len(wins) else 0.0),
            "best_return": float(returns.max()),
            "worst_return": float(returns.min()),
            "avg_holding_days": float(group["holding_days"].astype(float).mean()),
        })
    return sorted(rows, key=rank_key, reverse=True)


def scoped_summary_rows(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    df = pd.DataFrame(trades)
    scopes = {
        "all_2020_2026": df,
        "pre_2025_2020_2024": df[pd.to_numeric(df["buy_year"], errors="coerce") <= 2024],
        "post_2024_2025_2026": df[pd.to_numeric(df["buy_year"], errors="coerce") >= 2025],
    }
    rows = []
    for scope, subset in scopes.items():
        if subset.empty:
            continue
        rows.extend({"scope": scope, **row} for row in summary_rows(subset.to_dict("records")))
    return rows


def rank_key(row: dict[str, Any]) -> tuple[float, float, float]:
    return float(row["profit_factor"]), float(row["payoff_ratio"]), float(row["avg_return"])


def _keys(entries: pd.DataFrame) -> set[tuple[str, str]]:
    return {(str(r.code), str(r.signal_date)) for r in entries.itertuples()}


def _dynamic_stop(entry: float, high_watermark: float, fixed_stop: float | None, spec: ExitSpec) -> float | None:
    stop = fixed_stop
    if spec.trail_activate is not None and high_watermark / entry - 1 >= spec.trail_activate:
        trail = high_watermark * (1 - float(spec.trail_drawdown))
        stop = max(stop, trail) if stop is not None else trail
    return stop


def _stop_reason(stop: float, fixed_stop: float | None) -> str:
    return "stop_loss" if fixed_stop is not None and stop <= fixed_stop * 1.000001 else "trailing_stop"
