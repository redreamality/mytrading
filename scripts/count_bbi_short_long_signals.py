"""统计修复后 bbi_short_long 在多个窗口的全市场信号触发数。"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.strategies import get_strategy


def trading_days_in(start: str, end: str) -> list[date]:
    days = pd.bdate_range(start, end)
    return [d.date() for d in days]


def count(start: str, end: str, limit: int | None = None) -> tuple[int, int]:
    paths = MarketDataPaths(ROOT / "data")
    data = load_kline_data(paths, adjust="qfq", limit=limit)
    strat = get_strategy("bbi_short_long")
    tdays = trading_days_in(start, end)
    signals = strat.precompute_signals(data, tdays) or {}
    total_hits = sum(len(v) for v in signals.values())
    unique_codes = len(signals)
    return total_hits, unique_codes


if __name__ == "__main__":
    windows = [
        ("2024H1", "2024-01-01", "2024-06-30"),
        ("2024H2", "2024-07-01", "2024-12-31"),
        ("2025H1", "2025-01-01", "2025-06-30"),
        ("2025H2", "2025-07-01", "2025-12-31"),
        ("2026YTD", "2026-01-01", "2026-05-08"),
    ]
    limit_arg = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    limit = limit_arg if limit_arg > 0 else None
    print(f"limit={limit_arg if limit else 'all'}")
    for name, s, e in windows:
        hits, codes = count(s, e, limit=limit)
        print(f"  {name:8s} {s} ~ {e}  hits={hits:5d}  codes={codes:4d}")
