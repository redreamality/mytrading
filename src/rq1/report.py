from __future__ import annotations

from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from rq1.html_report import build_segment_section, build_summary_rows, render_html
from rq1.io_utils import ensure_dir, write_json
from rq1.plot import plot_index_with_segments, plot_segment_returns
from rq1.rotation import IndustryRotationPoint
from rq1.segments import UptrendSegment


def _fmt_date(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def _points_to_rows(points: list[IndustryRotationPoint]) -> list[dict[str, Any]]:
    rows = []
    for p in points:
        d = asdict(p)
        d["peak_excess_date"] = _fmt_date(p.peak_excess_date)
        rows.append(d)
    return rows


def _build_meta_stub(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "generated_at_utc": meta.get("generated_at_utc"),
        "start_date": meta.get("start_date"),
        "end_date": meta.get("end_date"),
        "index": meta.get("index"),
        "industry_universe": meta.get("industry_universe"),
        "ma_short": meta.get("ma_short"),
        "ma_long": meta.get("ma_long"),
        "min_segment_days": meta.get("min_segment_days"),
        "merge_gap_days": meta.get("merge_gap_days"),
        "top_n": meta.get("top_n"),
    }


def _persist_data(
    *,
    data_dir: Path,
    meta: dict[str, Any],
    meta_stub: dict[str, Any],
    coverage: dict[str, str],
    segments: list[UptrendSegment],
    segment_points: list[tuple[UptrendSegment, list[IndustryRotationPoint]]],
    rotation_summary: dict[str, Any],
) -> None:
    write_json(data_dir / "run_metadata.json", meta)
    write_json(
        data_dir / "uptrend_segments.json",
        {
            "meta": meta_stub,
            "coverage": coverage,
            "segments": [
                {
                    "start_date": _fmt_date(s.start),
                    "end_date": _fmt_date(s.end),
                    "days": s.days,
                    "index_return": s.index_return,
                }
                for s in segments
            ],
        },
    )
    write_json(
        data_dir / "segment_rotation.json",
        {
            "meta": meta_stub,
            "coverage": coverage,
            "segments": [
                {
                    "start_date": _fmt_date(seg.start),
                    "end_date": _fmt_date(seg.end),
                    "days": seg.days,
                    "index_return": seg.index_return,
                    "rotation": _points_to_rows(points),
                }
                for seg, points in segment_points
            ],
        },
    )
    write_json(
        data_dir / "rotation_summary.json",
        {**rotation_summary, "meta": meta_stub, "coverage": coverage},
    )


def generate_report(
    *,
    index_df: pd.DataFrame,
    segments: list[UptrendSegment],
    segment_points: list[tuple[UptrendSegment, list[IndustryRotationPoint]]],
    rotation_summary: dict[str, Any],
    out_dir: Path,
    top_n: int,
    meta: dict[str, Any],
) -> Path:
    ensure_dir(out_dir)
    charts_dir = ensure_dir(out_dir / "charts")
    data_dir = ensure_dir(out_dir / "data")

    meta_stub = _build_meta_stub(meta)
    coverage = {
        "index_min_date": _fmt_date(index_df["date"].min()),
        "index_max_date": _fmt_date(index_df["date"].max()),
    }
    _persist_data(
        data_dir=data_dir,
        meta=meta,
        meta_stub=meta_stub,
        coverage=coverage,
        segments=segments,
        segment_points=segment_points,
        rotation_summary=rotation_summary,
    )

    overview_png = charts_dir / "index_with_segments.png"
    plot_index_with_segments(
        index_df=index_df, segments=segments, out_png=overview_png
    )

    index_close = pd.Series(
        index_df["close"].astype(float).to_numpy(),
        index=pd.Index(index_df["date"], name="date"),
    )
    wide_close_path = Path(str(meta["industry_close_wide_path"]))
    ind_df = pd.read_csv(wide_close_path, encoding="utf-8-sig")
    ind_df["date"] = pd.to_datetime(ind_df["date"]).dt.date
    ind_close = ind_df.set_index("date").sort_index()

    seg_sections: list[str] = []
    for i, (seg, points) in enumerate(segment_points, start=1):
        png_name = f"segment_{i:03d}_{_fmt_date(seg.start)}_{_fmt_date(seg.end)}.png"
        plot_segment_returns(
            seg=seg,
            index_close=index_close,
            industry_close=ind_close,
            points=points,
            top_n=top_n,
            out_png=charts_dir / png_name,
        )
        seg_sections.append(
            build_segment_section(
                index=i, seg=seg, points=points, png_name=png_name
            )
        )

    sum_rows = build_summary_rows(rotation_summary)
    html = render_html(
        meta=meta,
        overview_png_name=overview_png.name,
        sum_rows=sum_rows,
        seg_sections=seg_sections,
    )

    out_html = out_dir / "report.html"
    out_html.write_text(html, encoding="utf-8")
    return out_html
