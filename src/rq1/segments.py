from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd


@dataclass(frozen=True)
class UptrendSegment:
    start: date
    end: date
    days: int
    index_return: float


def compute_uptrend_segments(
    index_daily: pd.DataFrame,
    *,
    ma_short: int,
    ma_long: int,
    min_segment_days: int,
    merge_gap_days: int,
) -> list[UptrendSegment]:
    if index_daily.empty:
        return []

    df = index_daily.copy()
    df = df.sort_values("date").reset_index(drop=True)
    close = pd.Series(df["close"].to_numpy(), index=pd.Index(df["date"], name="date"))

    ma_s = close.rolling(ma_short, min_periods=ma_short).mean()
    ma_l = close.rolling(ma_long, min_periods=ma_long).mean()
    up = (ma_s > ma_l).fillna(False)

    dates = list(up.index)
    segments_idx: list[tuple[int, int]] = []
    in_seg = False
    start_i = 0
    for i, is_up in enumerate(up.to_list()):
        if is_up and not in_seg:
            in_seg = True
            start_i = i
        if (not is_up) and in_seg:
            segments_idx.append((start_i, i - 1))
            in_seg = False
    if in_seg:
        segments_idx.append((start_i, len(dates) - 1))

    # Merge close-by segments (based on trading-day index distance)
    if merge_gap_days > 0 and segments_idx:
        merged: list[tuple[int, int]] = []
        cur_s, cur_e = segments_idx[0]
        for s, e in segments_idx[1:]:
            gap = s - cur_e - 1
            if gap <= merge_gap_days:
                cur_e = e
            else:
                merged.append((cur_s, cur_e))
                cur_s, cur_e = s, e
        merged.append((cur_s, cur_e))
        segments_idx = merged

    # Filter by min length
    segments_idx = [(s, e) for (s, e) in segments_idx if (e - s + 1) >= min_segment_days]

    out: list[UptrendSegment] = []
    for s, e in segments_idx:
        start = dates[s]
        end = dates[e]
        start_close = float(close.loc[start])
        end_close = float(close.loc[end])
        idx_ret = (end_close / start_close) - 1.0 if start_close else 0.0
        out.append(UptrendSegment(start=start, end=end, days=e - s + 1, index_return=idx_ret))
    return out
