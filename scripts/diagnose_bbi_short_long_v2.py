"""逐步打开 bbi_short_long 各个过滤步骤，看每步的命中漏斗。"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mytrading.indicators import compute_bbi, compute_dif, compute_rsv, bbi_deriv_uptrend
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.kline_loader import load_kline_data


def evaluate(hist: pd.DataFrame, *, bbi_min_window: int, max_window: int, bbi_q: float, m: int) -> dict:
    """对一行历史计算 BBI uptrend / RSV / DIF 各阶段命中。"""
    out = {"bbi": False, "rsv_long_se": False, "rsv_short_se": False,
           "rsv_short_low": False, "rsv_long_min": False, "dif": False}
    n_short, n_long = 3, 21
    need = max(n_short, n_long) + bbi_min_window + m
    if len(hist) < need:
        return out
    h = hist.copy()
    h["BBI"] = compute_bbi(h)
    out["bbi"] = bbi_deriv_uptrend(h["BBI"], min_window=bbi_min_window, max_window=max_window, q_threshold=bbi_q)

    h["RSV_short"] = compute_rsv(h, n_short)
    h["RSV_long"] = compute_rsv(h, n_long)
    win = h.iloc[-m:]
    ls = win["RSV_long"]
    ss = win["RSV_short"]
    out["rsv_long_se"] = bool(ls.iloc[0] >= 90 and ls.iloc[-1] >= 90)
    out["rsv_short_se"] = bool(ss.iloc[0] >= 90 and ss.iloc[-1] >= 90)
    out["rsv_short_low"] = bool((ss < 25).any())
    out["rsv_long_min"] = bool(ls.min() >= 70)

    h["DIF"] = compute_dif(h)
    out["dif"] = bool(h["DIF"].iloc[-1] > 0)
    return out


def funnel(date_str: str, limit: int, *, bbi_min_window: int, max_window: int, bbi_q: float, m: int) -> None:
    paths = MarketDataPaths(ROOT / "data")
    data = load_kline_data(paths, adjust="qfq", limit=limit)
    target = pd.Timestamp(date_str)

    keys = ["bbi", "rsv_long_se", "rsv_short_se", "rsv_short_low", "rsv_long_min", "dif"]
    counts: dict[str, int] = {k: 0 for k in keys}
    counts["all"] = 0
    eligible = 0

    for code, df in data.items():
        df = df.sort_values("date").reset_index(drop=True)
        df["_d"] = pd.to_datetime(df["date"], errors="coerce") if df["date"].dtype == "object" else pd.to_datetime(df["date"])
        hist = df[df["_d"] <= target].tail(max_window + 30)
        if len(hist) < bbi_min_window + 25 + m:
            continue
        eligible += 1
        r = evaluate(hist, bbi_min_window=bbi_min_window, max_window=max_window, bbi_q=bbi_q, m=m)
        for k in keys:
            if r[k]:
                counts[k] += 1
        if all(r.values()):
            counts["all"] += 1

    print(f"date={date_str}, eligible={eligible}, params=(min={bbi_min_window},max={max_window},q={bbi_q},m={m})")
    for k in keys:
        c = counts[k]
        print(f"  {k:20s} {c:5d} ({100*c/max(eligible,1):5.1f}%)")
    print(f"  {'ALL':20s} {counts['all']:5d}")


if __name__ == "__main__":
    date_str = sys.argv[1] if len(sys.argv) > 1 else "2025-09-30"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 1500
    print("=== Current params (Bug case) ===")
    funnel(date_str, limit, bbi_min_window=90, max_window=150, bbi_q=0.05, m=3)
    print("\n=== Proposed: BBI like bbi_kdj, m=3 ===")
    funnel(date_str, limit, bbi_min_window=20, max_window=60, bbi_q=0.10, m=3)
    print("\n=== Proposed: BBI like bbi_kdj, m=5 ===")
    funnel(date_str, limit, bbi_min_window=20, max_window=60, bbi_q=0.10, m=5)
    print("\n=== Proposed: BBI 60-day q=0.15, m=5 ===")
    funnel(date_str, limit, bbi_min_window=40, max_window=90, bbi_q=0.15, m=5)
