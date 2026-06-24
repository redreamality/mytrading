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
import run_keyk_big_bullish_feature_matrix as feature_matrix


BASE = "key_entry_reclaim2_stop5__big_no_stop"
TAIL = "time120"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    base_curves = _read_curves(Path(args.base_curves), BASE)
    base_summary = _read_base_summary(Path(args.base_summary), BASE)
    trades = _read_tail_trades(Path(args.tail_trades), TAIL)
    prices = _load_prices(Path(args.data_root), args.adjust, trades)
    rows, curves = [], []
    for weight in _weights(args.tail_weights):
        variant = f"reclaim2_big_tail{int(weight * 100)}"
        for window, base in sorted(base_curves.items()):
            start, end = base_summary[window]["start"], base_summary[window]["end"]
            tail_points, tail_series, tail_count = _tail_curve(base, trades, prices, start, end, args)
            points, series = _blend(base, tail_points, tail_series, weight)
            rows.append(_row(variant, window, start, end, series, base_summary[window], tail_count, weight))
            curves.extend(_curve_rows(variant, window, points, series))
    _write_outputs(out_dir, rows, curves, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Blend reclaim2+big with filtered signal time120 tail sleeve.")
    p.add_argument("--base-curves", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/equity_curves.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/backtest/keyk_reclaim2_filtered_tail_blend")
    p.add_argument("--tail-weights", default="0,0.05,0.10,0.15,0.20,0.25")
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--position-size", type=float, default=0.2)
    return p.parse_args()


def _read_curves(path: Path, variant: str) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["variant"] == variant:
                out.setdefault(row["window"], []).append({"date": row["date"], "point": row["point"], "equity": float(row["equity_norm"])})
    return out


def _read_base_summary(path: Path, variant: str) -> dict[str, dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {
            row["window"]: {"start": row["start"], "end": row["end"], "trades": int(row["total_trades"])}
            for row in csv.DictReader(f) if row["variant"] == variant
        }


def _read_tail_trades(path: Path, variant: str) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [{**row, "return": float(row["return"])} for row in csv.DictReader(f) if row["variant"] == variant]


def _load_prices(data_root: Path, adjust: str, trades: list[dict[str, Any]]) -> dict[str, pd.DataFrame]:
    out = {}
    for code in sorted({row["code"] for row in trades}):
        path = data_root / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
        df = pd.read_csv(path, encoding="utf-8-sig")
        df["date"] = pd.to_datetime(df["date"]).dt.date
        out[code] = df.set_index("date")
    return out


def _weights(raw: str) -> list[float]:
    return [float(item.strip()) for item in raw.split(",") if item.strip()]


def _tail_curve(base_points, trades, prices, start: str, end: str, args) -> tuple[list[dict[str, str]], np.ndarray, int]:
    dates = [pd.Timestamp(p["date"]).date() for p in base_points if p["point"] != "start"]
    start_day, end_day = pd.Timestamp(start).date(), pd.Timestamp(end).date()
    candidates = sorted([t for t in trades if start_day <= pd.Timestamp(t["buy_date"]).date() <= end_day], key=lambda t: (t["buy_date"], t["code"]))
    accepted = _accepted_trades(candidates, args.max_positions)
    cash, series = 1.0, []
    for day in dates:
        cash -= _cash_for_buys(day, accepted, args.position_size)
        cash += _cash_from_sells(day, accepted, args.position_size)
        active_value = sum(_position_value(t, prices, day, args.position_size) for t in accepted if _is_active(t, day))
        series.append(cash + active_value)
    points = [{"date": p["date"], "point": p["point"]} for p in base_points if p["point"] != "start"]
    return points, np.array(series, dtype=float), len(accepted)


def _accepted_trades(candidates: list[dict[str, Any]], max_positions: int) -> list[dict[str, Any]]:
    accepted: list[dict[str, Any]] = []
    for trade in candidates:
        buy = pd.Timestamp(trade["buy_date"]).date()
        active = [t for t in accepted if pd.Timestamp(t["buy_date"]).date() <= buy <= pd.Timestamp(t["sell_date"]).date()]
        if len(active) < max_positions:
            accepted.append(trade)
    return accepted


def _cash_from_sells(day, trades, position_size: float) -> float:
    return sum(position_size * (1 + float(t["return"])) for t in trades if pd.Timestamp(t["sell_date"]).date() == day)


def _cash_for_buys(day, trades, position_size: float) -> float:
    return sum(position_size for t in trades if pd.Timestamp(t["buy_date"]).date() == day)


def _is_active(trade: dict[str, Any], day) -> bool:
    return pd.Timestamp(trade["buy_date"]).date() <= day < pd.Timestamp(trade["sell_date"]).date()


def _position_value(trade: dict[str, Any], prices: dict[str, pd.DataFrame], day, position_size: float) -> float:
    df = prices[trade["code"]]
    if day not in df.index:
        return position_size
    return position_size * float(df.loc[day, "close"]) / float(trade["buy_price"])


def _blend(base_points, tail_points, tail_series, tail_weight: float) -> tuple[list[dict[str, str]], np.ndarray]:
    base = np.array([float(p["equity"]) for p in base_points if p["point"] != "start"], dtype=float)
    return tail_points, base * (1 - tail_weight) + tail_series * tail_weight


def _row(variant: str, window: str, start: str, end: str, series: np.ndarray, base, tail_trades: int, weight: float) -> dict[str, Any]:
    return {
        "variant": variant, "window": window, "start": start, "end": end, "tail_weight": weight,
        "total_return": float(series[-1] - 1), "max_drawdown": _max_drawdown(series),
        "sharpe_ratio": _sharpe(series), "base_trades": base["trades"],
        "tail_trades": tail_trades, "total_trades": int(base["trades"]) + (tail_trades if weight > 0 else 0),
    }


def _curve_rows(variant: str, window: str, points, series: np.ndarray) -> list[dict[str, Any]]:
    peak = np.maximum.accumulate(series)
    return [{"variant": variant, "window": window, "date": p["date"], "point": p["point"], "equity_norm": float(e), "drawdown": float(d)} for p, e, d in zip(points, series, (peak - series) / peak)]


def _max_drawdown(series: np.ndarray) -> float:
    peak = np.maximum.accumulate(series)
    return float(np.max((peak - series) / peak))


def _sharpe(series: np.ndarray) -> float:
    returns = np.diff(series) / series[:-1]
    if len(returns) < 2 or float(np.std(returns, ddof=1)) == 0.0:
        return 0.0
    return float((float(np.mean(returns)) - 0.03 / 252) * 252 / (np.std(returns, ddof=1) * np.sqrt(252)))


def _write_outputs(out_dir: Path, rows, curves, args) -> None:
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "equity_curves.csv", curves)
    aggregates = feature_matrix._aggregate(rows)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "aggregates": aggregates, "rows": rows}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    feature_matrix._write_readme(out_dir / "README.md", aggregates)


if __name__ == "__main__":
    raise SystemExit(main())
