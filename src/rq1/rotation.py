from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from rq1.segments import UptrendSegment


@dataclass(frozen=True)
class IndustryRotationPoint:
    code: str
    name: str
    peak_excess_date: date
    peak_excess_value: float
    segment_return: float
    segment_excess_return: float


def compute_rotation_for_segment(
    *,
    segment: UptrendSegment,
    index_close: pd.Series,
    industry_close: pd.DataFrame,
    industry_name: dict[str, str],
) -> list[IndustryRotationPoint]:
    seg_dates = [d for d in index_close.index if segment.start <= d <= segment.end]
    if not seg_dates:
        return []

    idx0 = float(index_close.loc[segment.start])
    idx_ret = (index_close.loc[seg_dates] / idx0) - 1.0

    points: list[IndustryRotationPoint] = []
    for code in industry_close.columns:
        ser = industry_close[code]
        if segment.start not in ser.index:
            continue
        start_close = ser.loc[segment.start]
        if pd.isna(start_close) or float(start_close) == 0.0:
            continue

        ret = (ser.loc[seg_dates] / float(start_close)) - 1.0
        excess = ret - idx_ret
        excess = excess.dropna()
        if excess.empty:
            continue

        peak_date = excess.idxmax()
        peak_val = float(excess.loc[peak_date])

        end_close = ser.loc[segment.end]
        seg_ret = float(end_close) / float(start_close) - 1.0 if pd.notna(end_close) else float("nan")
        seg_excess_ret = float(excess.loc[segment.end]) if segment.end in excess.index else float("nan")

        points.append(
            IndustryRotationPoint(
                code=code,
                name=industry_name.get(code, code),
                peak_excess_date=peak_date,
                peak_excess_value=peak_val,
                segment_return=seg_ret,
                segment_excess_return=seg_excess_ret,
            )
        )

    points.sort(key=lambda p: (p.peak_excess_date, -p.peak_excess_value, p.name))
    return points


def summarize_rotation(
    *,
    segments_points: list[tuple[UptrendSegment, list[IndustryRotationPoint]]],
    top_k: int,
) -> dict[str, Any]:
    pos_map: dict[str, list[float]] = {}
    topk_count: dict[str, int] = {}
    seg_count: dict[str, int] = {}

    for _seg, points in segments_points:
        n = len(points)
        if n == 0:
            continue
        denom = (n - 1) if n > 1 else 1

        # position by rotation order (date-based)
        for i, p in enumerate(points):
            pos = i / denom
            pos_map.setdefault(p.code, []).append(pos)
            seg_count[p.code] = seg_count.get(p.code, 0) + 1

        # Top-K by peak_excess_value
        top = sorted(points, key=lambda p: p.peak_excess_value, reverse=True)[: min(top_k, n)]
        for p in top:
            topk_count[p.code] = topk_count.get(p.code, 0) + 1

    summary = []
    for code, positions in pos_map.items():
        arr = np.array(positions, dtype=float)
        summary.append(
            {
                "code": code,
                "mean_peak_position": float(np.mean(arr)),
                "median_peak_position": float(np.median(arr)),
                "segments_covered": int(seg_count.get(code, len(positions))),
                "topk_frequency": int(topk_count.get(code, 0)),
            }
        )

    summary.sort(key=lambda r: (r["mean_peak_position"], -r["topk_frequency"], r["code"]))
    return {"top_k": int(top_k), "industries": summary}

