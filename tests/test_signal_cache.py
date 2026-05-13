from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.backtest.signal_cache import filter_by_date, normalize_input_dates


def test_filter_by_date_uses_sorted_datetime_boundaries() -> None:
    frame = pd.DataFrame({
        "date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]),
        "close": [10.0, 11.0, 12.0],
    })

    le = filter_by_date(frame, date(2024, 1, 2), "le")
    eq = filter_by_date(frame, date(2024, 1, 2), "eq")

    assert le["close"].tolist() == [10.0, 11.0]
    assert eq["close"].tolist() == [11.0]


def test_normalize_input_dates_reuses_already_normalized_frames() -> None:
    frame = pd.DataFrame({
        "date": pd.to_datetime(["2024-01-01", "2024-01-02"]),
        "close": [10.0, 11.0],
    })

    normalized = normalize_input_dates({"000001": frame})

    assert normalized["000001"] is frame
