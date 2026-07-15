from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from mytrading.factors.first_yellow_pullback_scan import analyze_first_yellow_pullback
from mytrading.factors.zhixing_lines import get_zhixing_line_series
from mytrading.backtest.first_yellow_pullback_dashboard_actions import (
    build_first_yellow_pullback_actions,
    dashboard_date_position,
)


def enrich_first_yellow_pullback_case(
    case: dict[str, Any],
    *,
    metadata: dict[str, Any],
    data_root: Path,
    adjust: str,
    market_cache: dict[str, tuple[pd.DataFrame, pd.Series, pd.Series]],
) -> dict[str, Any]:
    frame, white, yellow = _market_data(case["code"], data_root, adjust, market_cache)
    params = metadata["params"]
    signal_pos = dashboard_date_position(frame, case["buy_signal_date"])
    analysis = _signal_analysis(frame, signal_pos, params)
    start_day = case["prices"][0]["date"] if case["prices"] else case["buy_signal_date"]
    if analysis.current_anchor is not None:
        start_day = min(start_day, str(frame.iloc[max(0, analysis.current_anchor - 5)]["date"]))
    end_day = case["prices"][-1]["date"] if case["prices"] else case["final_sell_date"]
    prices = _chart_prices(frame, white, yellow, start_day, end_day)
    actions = build_first_yellow_pullback_actions(
        case, frame, white, yellow, analysis, signal_pos, params
    )
    return {
        **case,
        "window": metadata["window"],
        "regime": metadata["regime"],
        "source_report": metadata["source_report"],
        "profile": metadata["profile"],
        "exit_kind": _exit_kind(case),
        "outcome": "win" if case["weighted_return"] > 0 else "loss",
        "rules": _rules(params),
        "prices": prices,
        "actions": actions,
    }


def _market_data(code, data_root, adjust, cache):
    if code not in cache:
        path = data_root / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
        frame = pd.read_csv(path, dtype={"date": str}, encoding="utf-8-sig")
        frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.date.astype(str)
        for column in ("open", "high", "low", "close", "volume"):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame = frame.dropna(subset=["date", "open", "high", "low", "close"])
        frame = frame.sort_values("date").drop_duplicates("date").reset_index(drop=True)
        white, yellow = get_zhixing_line_series(frame)
        cache[code] = (frame, white.astype(float), yellow.astype(float))
    return cache[code]


def _signal_analysis(frame, signal_pos, params):
    if signal_pos is None:
        return analyze_first_yellow_pullback(pd.DataFrame())
    return analyze_first_yellow_pullback(
        frame.iloc[: signal_pos + 1],
        lookback_days=int(params.get("lookback_days", 120)),
        min_white_above_days=int(params.get("min_white_above_days", 20)),
        max_reclaim_days=params.get("max_reclaim_days"),
        max_touch_breach_pct=params.get("max_touch_breach_pct"),
        yellow_slope_days=int(params.get("yellow_slope_days", 0)),
        min_yellow_slope_pct=float(params.get("min_yellow_slope_pct", -1.0)),
    )


def _chart_prices(frame, white, yellow, start_day, end_day):
    mask = frame["date"].between(start_day, end_day)
    rows = []
    for idx in frame.index[mask]:
        row = frame.loc[idx]
        rows.append(
            {
                "date": str(row["date"]),
                "open": _number(row["open"]),
                "high": _number(row["high"]),
                "low": _number(row["low"]),
                "close": _number(row["close"]),
                "volume": _number(row.get("volume", 0)),
                "white": _optional_number(white.iloc[idx]),
                "yellow": _optional_number(yellow.iloc[idx]),
            }
        )
    return rows


def _exit_kind(case: dict[str, Any]) -> str:
    keys = set(case.get("reason_keys", []))
    if any("黄线止损" in str(sell.get("exit_reason", "")) for sell in case["sells"]):
        return "yellow_stop"
    if "strategy_stop_loss" in keys:
        return "stop"
    if any("白线" in str(sell.get("exit_reason", "")) for sell in case["sells"]):
        return "white"
    if "halt_liquidation" in keys:
        return "halt"
    return "other"


def _rules(params: dict[str, Any]) -> dict[str, Any]:
    return {
        "fly_enabled": float(params.get("fly_trim_ratio", 0)) > 0,
        "fly_trim_ratio": float(params.get("fly_trim_ratio", 0)),
        "yellow_exit_confirm_days": int(params.get("yellow_exit_confirm_days", 2)),
        "white_exit_min_profit": float(params.get("white_exit_min_profit", 0.03)),
        "white_exit_confirm_days": int(params.get("white_exit_confirm_days", 1)),
        "stop_tick_buffer": float(params.get("stop_tick_buffer", 0.05)),
    }


def _number(value: Any) -> float:
    return round(float(value), 4)


def _optional_number(value: Any) -> float | None:
    return None if not np.isfinite(value) else _number(value)
