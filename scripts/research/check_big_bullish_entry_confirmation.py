from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from mytrading.strategies import BigBullishStrategy


ROOT = Path(__file__).resolve().parents[2]
DETAIL = ROOT / "artifacts/research/big_bullish_entry_timing_matrix/event_gain_detail.csv"
KLINE_DIR = ROOT / "data/kline/cn-equity/day/hfq"


def main() -> int:
    detail = pd.read_csv(DETAIL, dtype={"code": str})
    expected_rows = detail[detail["variant"].eq("hold_low_2d")]
    expected = set(zip(expected_rows["code"], expected_rows["entry_date"]))
    data = _load_data(sorted(set(detail["code"])))
    trading_days = sorted(pd.to_datetime(expected_rows["entry_date"]).dt.date.unique())
    strategy = BigBullishStrategy(entry_confirm_days=2, entry_low_buffer=0.98)
    signals = strategy.precompute_signals(data, trading_days) or {}
    actual = {(code, str(day)) for code, days in signals.items() for day in days}
    result = {
        "expected": len(expected),
        "actual": len(actual),
        "missing": len(expected - actual),
        "extra": len(actual - expected),
        "missing_examples": sorted(expected - actual)[:5],
        "extra_examples": sorted(actual - expected)[:5],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not (expected - actual or actual - expected) else 1


def _load_data(codes: list[str]) -> dict[str, pd.DataFrame]:
    data = {}
    for code in codes:
        path = KLINE_DIR / f"{code}.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path, dtype={"date": str}, encoding="utf-8-sig")
        df["date"] = pd.to_datetime(df["date"])
        data[code] = df
    return data


if __name__ == "__main__":
    raise SystemExit(main())
