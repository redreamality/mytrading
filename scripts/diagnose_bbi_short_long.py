"""诊断脚本：统计 bbi_short_long 各过滤步骤的命中率，定位为什么全市场无信号。"""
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


N_SHORT = 3
N_LONG = 21
M = 3
BBI_MIN_WINDOW = 90
MAX_WINDOW = 150
BBI_Q_THRESHOLD = 0.05
RSV_LONG_START_END = 90.0
RSV_SHORT_START_END = 90.0
RSV_SHORT_LOW = 25.0
RSV_LONG_MIN = 70.0


def diagnose(hist: pd.DataFrame) -> str:
    if len(hist) < BBI_MIN_WINDOW + max(N_SHORT, N_LONG) + M:
        return "data_too_short"
    hist = hist.copy()
    hist["BBI"] = compute_bbi(hist)
    if not bbi_deriv_uptrend(
        hist["BBI"],
        min_window=BBI_MIN_WINDOW,
        max_window=MAX_WINDOW,
        q_threshold=BBI_Q_THRESHOLD,
    ):
        return "fail_bbi_uptrend"
    hist["RSV_short"] = compute_rsv(hist, N_SHORT)
    hist["RSV_long"] = compute_rsv(hist, N_LONG)
    win = hist.iloc[-M:]
    long_s = win["RSV_long"]
    short_s = win["RSV_short"]
    if not (long_s.iloc[0] >= RSV_LONG_START_END and long_s.iloc[-1] >= RSV_LONG_START_END):
        return "fail_rsv_long_start_end"
    if not (short_s.iloc[0] >= RSV_SHORT_START_END and short_s.iloc[-1] >= RSV_SHORT_START_END):
        return "fail_rsv_short_start_end"
    if not (short_s < RSV_SHORT_LOW).any():
        return "fail_rsv_short_has_low"
    if long_s.min() < RSV_LONG_MIN:
        return "fail_rsv_long_min"
    hist["DIF"] = compute_dif(hist)
    if hist["DIF"].iloc[-1] <= 0:
        return "fail_dif"
    return "PASS"


def main(test_date: str = "2025-06-30", limit: int = 800) -> None:
    paths = MarketDataPaths(ROOT / "data")
    data = load_kline_data(paths, adjust="qfq", limit=limit)
    print(f"Loaded {len(data)} stocks")

    target = pd.Timestamp(test_date)
    counter: Counter[str] = Counter()
    pass_codes: list[str] = []

    for code, df in data.items():
        df = df.sort_values("date").reset_index(drop=True)
        if df["date"].dtype == "object":
            df["_d"] = pd.to_datetime(df["date"], errors="coerce")
        else:
            df["_d"] = pd.to_datetime(df["date"])
        hist = df[df["_d"] <= target]
        if hist.empty:
            counter["no_data_before_date"] += 1
            continue
        result = diagnose(hist.tail(MAX_WINDOW + 30))
        counter[result] += 1
        if result == "PASS":
            pass_codes.append(code)

    print("\n=== Filter funnel (date={}) ===".format(test_date))
    for k, v in counter.most_common():
        print(f"  {k:35s} {v}")
    print(f"\nPASS codes (up to 20): {pass_codes[:20]}")


def near_miss_for_code(code: str, test_date: str = "2025-06-30") -> None:
    """对单只票打印最后几天的因子值，用于人工审查。"""
    paths = MarketDataPaths(ROOT / "data")
    data = load_kline_data(paths, adjust="qfq")
    if code not in data:
        print(f"{code} not loaded")
        return
    df = data[code].sort_values("date").reset_index(drop=True)
    target = pd.Timestamp(test_date)
    if df["date"].dtype == "object":
        df["_d"] = pd.to_datetime(df["date"], errors="coerce")
    else:
        df["_d"] = pd.to_datetime(df["date"])
    hist = df[df["_d"] <= target].tail(MAX_WINDOW)
    hist = hist.copy()
    hist["BBI"] = compute_bbi(hist)
    hist["RSV_short"] = compute_rsv(hist, N_SHORT)
    hist["RSV_long"] = compute_rsv(hist, N_LONG)
    hist["DIF"] = compute_dif(hist)
    print(hist[["date", "close", "BBI", "RSV_short", "RSV_long", "DIF"]].tail(10))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "single":
        near_miss_for_code(args[1], args[2] if len(args) > 2 else "2025-06-30")
    else:
        date_arg = args[0] if args else "2025-06-30"
        limit_arg = int(args[1]) if len(args) > 1 else 800
        main(date_arg, limit_arg)
