from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from rq1.rotation import compute_rotation_for_segment
from rq1.segments import UptrendSegment


def _dates(start: date, n: int) -> list[date]:
    return [start + timedelta(days=i) for i in range(n)]


def test_rotation_order_tiebreaks() -> None:
    dates = _dates(date(2020, 1, 1), 3)
    seg = UptrendSegment(start=dates[0], end=dates[-1], days=3, index_return=0.0)

    index_close = pd.Series([100.0, 100.0, 100.0], index=pd.Index(dates, name="date"))
    industry_close = pd.DataFrame(
        {
            "A": [100.0, 110.0, 110.0],  # peak date = day2 (0.10)
            "C": [100.0, 105.0, 104.0],  # peak date = day2 (0.05)
            "B": [100.0, 110.0, 120.0],  # peak date = day3 (0.20)
        },
        index=pd.Index(dates, name="date"),
    )
    name = {"A": "行业A", "B": "行业B", "C": "行业C"}

    points = compute_rotation_for_segment(
        segment=seg,
        index_close=index_close,
        industry_close=industry_close,
        industry_name=name,
    )

    assert [p.code for p in points] == ["A", "C", "B"]
    assert points[0].peak_excess_date == dates[1]
    assert abs(points[0].peak_excess_value - 0.10) < 1e-9
    assert abs(points[0].segment_return - 0.10) < 1e-9


def test_rotation_skips_missing_start_value() -> None:
    dates = _dates(date(2020, 1, 1), 3)
    seg = UptrendSegment(start=dates[0], end=dates[-1], days=3, index_return=0.0)

    index_close = pd.Series([100.0, 100.0, 100.0], index=pd.Index(dates, name="date"))
    industry_close = pd.DataFrame(
        {
            "A": [float("nan"), 110.0, 110.0],
            "B": [100.0, 101.0, 102.0],
        },
        index=pd.Index(dates, name="date"),
    )

    points = compute_rotation_for_segment(
        segment=seg,
        index_close=index_close,
        industry_close=industry_close,
        industry_name={"A": "A", "B": "B"},
    )

    assert [p.code for p in points] == ["B"]


def test_rotation_name_tiebreak_when_peak_equal() -> None:
    dates = _dates(date(2020, 1, 1), 3)
    seg = UptrendSegment(start=dates[0], end=dates[-1], days=3, index_return=0.0)

    index_close = pd.Series([100.0, 100.0, 100.0], index=pd.Index(dates, name="date"))
    industry_close = pd.DataFrame(
        {
            "A": [100.0, 110.0, 110.0],
            "B": [100.0, 110.0, 110.0],
        },
        index=pd.Index(dates, name="date"),
    )
    names = {"A": "b", "B": "a"}

    points = compute_rotation_for_segment(
        segment=seg,
        index_close=index_close,
        industry_close=industry_close,
        industry_name=names,
    )

    assert [p.code for p in points] == ["B", "A"]


def test_rotation_handles_missing_end_value() -> None:
    dates = _dates(date(2020, 1, 1), 3)
    seg = UptrendSegment(start=dates[0], end=dates[-1], days=3, index_return=0.0)

    index_close = pd.Series([100.0, 100.0, 100.0], index=pd.Index(dates, name="date"))
    industry_close = pd.DataFrame(
        {
            "A": [100.0, 110.0, float("nan")],
        },
        index=pd.Index(dates, name="date"),
    )

    points = compute_rotation_for_segment(
        segment=seg,
        index_close=index_close,
        industry_close=industry_close,
        industry_name={"A": "A"},
    )

    assert [p.code for p in points] == ["A"]
    assert pd.isna(points[0].segment_return)
