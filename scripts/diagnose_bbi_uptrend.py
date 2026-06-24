"""比较不同 BBI uptrend 参数下的命中率。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mytrading.indicators import compute_bbi, bbi_deriv_uptrend
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.kline_loader import load_kline_data


def run(date_str: str, limit: int = 500) -> None:
    paths = MarketDataPaths(ROOT / "data")
    data = load_kline_data(paths, adjust="qfq", limit=limit)
    target = pd.Timestamp(date_str)

    configs = [
        ("bbi_kdj like (min=20,max=60,q=0.10)", 20, 60, 0.10),
        ("loose (min=90,max=150,q=0.20)", 90, 150, 0.20),
        ("medium (min=90,max=150,q=0.10)", 90, 150, 0.10),
        ("current (min=90,max=150,q=0.05)", 90, 150, 0.05),
        ("strict (min=90,max=150,q=0.00)", 90, 150, 0.00),
    ]
    counters = {name: 0 for name, *_ in configs}
    eligible = 0
    sample_pass: list[str] = []

    for code, df in data.items():
        df = df.sort_values("date").reset_index(drop=True)
        if df["date"].dtype == "object":
            df["_d"] = pd.to_datetime(df["date"], errors="coerce")
        else:
            df["_d"] = pd.to_datetime(df["date"])
        hist = df[df["_d"] <= target].tail(200)
        if len(hist) < 120:
            continue
        eligible += 1
        bbi = compute_bbi(hist).dropna()
        for name, mn, mx, q in configs:
            if bbi_deriv_uptrend(bbi, min_window=mn, max_window=mx, q_threshold=q):
                counters[name] += 1
                if name.startswith("current") and len(sample_pass) < 5:
                    sample_pass.append(code)

    print(f"date={date_str}, eligible_stocks={eligible}")
    for name, *_ in configs:
        c = counters[name]
        pct = 100 * c / eligible if eligible else 0
        print(f"  {name:42s} pass={c:4d} ({pct:5.1f}%)")
    if sample_pass:
        print(f"sample current-pass: {sample_pass}")


if __name__ == "__main__":
    for d in sys.argv[1:] or ["2025-06-30"]:
        run(d, 1500)
        print()
