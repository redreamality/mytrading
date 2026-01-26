from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from rq1.segments import compute_uptrend_segments


def _dates(start: date, n: int) -> list[date]:
    return [start + timedelta(days=i) for i in range(n)]


def test_segments_ma1_ma2_equiv_to_daily_up() -> None:
    """
    With ma_short=1, ma_long=2 and min_periods=2:
    uptrend <=> close[t] > close[t-1]
    """
    dates = _dates(date(2020, 1, 1), 8)
    close = [1, 2, 3, 2, 3, 4, 3, 4]  # up, up, down, up, up, down, up
    df = pd.DataFrame({"date": dates, "close": close})

    segs = compute_uptrend_segments(
        df,
        ma_short=1,
        ma_long=2,
        min_segment_days=1,
        merge_gap_days=0,
    )

    assert [(s.start, s.end, s.days) for s in segs] == [
        (dates[1], dates[2], 2),
        (dates[4], dates[5], 2),
        (dates[7], dates[7], 1),
    ]


def test_segments_merge_gap_days() -> None:
    dates = _dates(date(2020, 1, 1), 8)
    close = [1, 2, 3, 2, 3, 4, 3, 4]
    df = pd.DataFrame({"date": dates, "close": close})

    segs = compute_uptrend_segments(
        df,
        ma_short=1,
        ma_long=2,
        min_segment_days=1,
        merge_gap_days=1,
    )
    assert len(segs) == 1
    assert segs[0].start == dates[1]
    assert segs[0].end == dates[7]
    assert segs[0].days == 7


def test_segments_min_segment_days_filtering() -> None:
    dates = _dates(date(2020, 1, 1), 8)
    close = [1, 2, 3, 2, 3, 4, 3, 4]
    df = pd.DataFrame({"date": dates, "close": close})

    segs = compute_uptrend_segments(
        df,
        ma_short=1,
        ma_long=2,
        min_segment_days=3,
        merge_gap_days=0,
    )
    assert segs == []


def test_segments_empty_input() -> None:
    df = pd.DataFrame({"date": [], "close": []})
    segs = compute_uptrend_segments(
        df,
        ma_short=5,
        ma_long=20,
        min_segment_days=1,
        merge_gap_days=0,
    )
    assert segs == []


def test_segments_all_down_no_segments() -> None:
    dates = _dates(date(2020, 1, 1), 6)
    close = [6, 5, 4, 3, 2, 1]
    df = pd.DataFrame({"date": dates, "close": close})

    segs = compute_uptrend_segments(
        df,
        ma_short=1,
        ma_long=2,
        min_segment_days=1,
        merge_gap_days=0,
    )
    assert segs == []


def test_segments_all_up_single_segment() -> None:
    dates = _dates(date(2020, 1, 1), 6)
    close = [1, 2, 3, 4, 5, 6]
    df = pd.DataFrame({"date": dates, "close": close})

    segs = compute_uptrend_segments(
        df,
        ma_short=1,
        ma_long=2,
        min_segment_days=1,
        merge_gap_days=0,
    )
    assert len(segs) == 1
    assert segs[0].start == dates[1]
    assert segs[0].end == dates[-1]
