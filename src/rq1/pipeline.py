from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from tqdm import tqdm

from rq1.cache import CachePaths, ProvenanceStore
from rq1.data_sources import fetch_sh000001_daily, fetch_sw1_daily, fetch_sw1_industries
from rq1.dates import parse_date
from rq1.io_utils import ensure_dir, write_json
from rq1.report import generate_report
from rq1.rotation import compute_rotation_for_segment, summarize_rotation
from rq1.segments import UptrendSegment, compute_uptrend_segments


@dataclass(frozen=True)
class RQ1Config:
    start: str
    end: str
    ma_short: int
    ma_long: int
    min_segment_days: int
    merge_gap_days: int
    top_n: int
    max_segments: int
    force_refresh: bool
    cache_dir: Path
    output_dir: Path
    industries: list[str]


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _wide_close_df(
    *,
    index_dates: list,
    industry_frames: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    out = pd.DataFrame({"date": index_dates})
    for code, df in industry_frames.items():
        ser = df.set_index("date")["close"].astype(float)
        aligned = ser.reindex(index_dates).ffill()
        out[code] = aligned.to_numpy()
    return out


def run_rq1(cfg: RQ1Config) -> None:
    cache = CachePaths(cfg.cache_dir)
    ensure_dir(cache.base_dir)
    prov = ProvenanceStore(cache.provenance_path)

    start_d = parse_date(cfg.start)
    end_d = parse_date(cfg.end)
    if start_d > end_d:
        raise ValueError("start date must be <= end date")

    # 1) Fetch index
    idx_df, idx_source = fetch_sh000001_daily(
        cache=cache, prov=prov, start=cfg.start, end=cfg.end, force_refresh=cfg.force_refresh
    )
    if idx_df.empty:
        raise RuntimeError("sh000001 data is empty")

    idx_df = idx_df.sort_values("date").reset_index(drop=True)
    index_dates = idx_df["date"].tolist()
    index_close = pd.Series(idx_df["close"].astype(float).to_numpy(), index=pd.Index(index_dates, name="date"))

    # 2) Fetch SW1 list
    sw1_list, sw1_source = fetch_sw1_industries(cache=cache, prov=prov, force_refresh=cfg.force_refresh)
    selected = sw1_list
    if cfg.industries:
        wanted = {c.strip() for c in cfg.industries}
        selected = [x for x in sw1_list if x.code in wanted]
        missing = wanted - {x.code for x in selected}
        if missing:
            raise ValueError(f"Unknown SW1 codes: {sorted(missing)}")

    # 3) Fetch SW1 daily series
    industry_frames: dict[str, pd.DataFrame] = {}
    industry_name: dict[str, str] = {x.code: x.name for x in selected}

    for industry in tqdm(selected, desc="Fetch SW1 daily", unit="industry"):
        df, _src = fetch_sw1_daily(
            cache=cache,
            prov=prov,
            industry=industry,
            start=cfg.start,
            end=cfg.end,
            force_refresh=cfg.force_refresh,
        )
        if df.empty:
            continue
        industry_frames[industry.code] = df

    if not industry_frames:
        raise RuntimeError("No SW1 industry data fetched.")

    # 4) Align closes to index calendar and persist wide close file for reporting
    output_dir = ensure_dir(cfg.output_dir)
    data_dir = ensure_dir(output_dir / "data")
    wide_close = _wide_close_df(index_dates=index_dates, industry_frames=industry_frames)
    wide_close_path = data_dir / "industry_close_wide.csv"
    wide_close.to_csv(wide_close_path, index=False, encoding="utf-8-sig")

    # 5) Uptrend segments
    segments = compute_uptrend_segments(
        idx_df,
        ma_short=cfg.ma_short,
        ma_long=cfg.ma_long,
        min_segment_days=cfg.min_segment_days,
        merge_gap_days=cfg.merge_gap_days,
    )
    if cfg.max_segments and cfg.max_segments > 0:
        segments = segments[: cfg.max_segments]

    # 6) Rotation analysis per segment
    ind_close = wide_close.copy()
    ind_close["date"] = pd.to_datetime(ind_close["date"]).dt.date
    ind_close = ind_close.set_index("date").sort_index()

    seg_points: list[tuple[UptrendSegment, list]] = []
    for seg in segments:
        points = compute_rotation_for_segment(
            segment=seg,
            index_close=index_close,
            industry_close=ind_close,
            industry_name=industry_name,
        )
        seg_points.append((seg, points))

    summary = summarize_rotation(segments_points=seg_points, top_k=max(3, min(10, len(industry_frames))))

    # enrich summary with industry names for report display
    for row in summary.get("industries", []):
        row["name"] = industry_name.get(row["code"], row["code"])

    meta: dict[str, Any] = {
        "generated_at_utc": _utc_iso(),
        "start_date": str(start_d),
        "end_date": str(end_d),
        "index": "sh000001",
        "industry_universe": "sw1",
        "index_source": idx_source,
        "sw1_list_source": sw1_source,
        "ma_short": cfg.ma_short,
        "ma_long": cfg.ma_long,
        "min_segment_days": cfg.min_segment_days,
        "merge_gap_days": cfg.merge_gap_days,
        "top_n": cfg.top_n,
        "max_segments": cfg.max_segments,
        "force_refresh": cfg.force_refresh,
        "industry_close_wide_path": str(wide_close_path),
    }

    write_json(output_dir / "run_metadata.json", meta)

    report_path = generate_report(
        index_df=idx_df,
        segments=segments,
        segment_points=seg_points,
        rotation_summary=summary,
        out_dir=output_dir,
        top_n=cfg.top_n,
        meta=meta,
    )

    (output_dir / "REPORT_PATH.txt").write_text(str(report_path), encoding="utf-8")

