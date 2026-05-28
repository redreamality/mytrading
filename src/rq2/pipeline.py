from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from rq2.event_study import (
    render_signal_validation_md,
    step5_event_study,
    validate_signal_historical,
)
from rq2.funnel import (
    step1_signal_pool,
    step2_industry_map,
    step3_earnings_confirmation,
    step4_valuation_tag,
)
from rq2.paths import DEFAULT_CACHE_DIR, DEFAULT_OUTPUT_DIR, PRICE_HIKE_TABLE_PATH, RQ2CachePaths
from rq2.report import write_outputs
from rq2.sources.akshare_financials import (
    cache_financials,
    check_earnings_confirmation,
    fetch_quarterly_financials,
)
from rq2.sources.juchao import (
    DEFAULT_KEYWORDS,
    cache_announcements,
    search_price_announcements,
)


@dataclass(frozen=True)
class RQ2Config:
    start: str
    end: str
    cache_dir: Path = DEFAULT_CACHE_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    force_refresh: bool = False
    symbols: tuple[str, ...] = ()
    keywords: tuple[str, ...] = field(default=DEFAULT_KEYWORDS)
    codes: tuple[str, ...] = ()
    lookback_quarters: int = 6
    announcement_lookback_days: int = 540
    min_confirmation_score: int = 3
    smoke: bool = False
    run_date: date | None = None
    skip_backtest: bool = False
    validation_start: str = "2016-07-01"
    validation_end: str = "2024-12-31"


@dataclass(frozen=True)
class RQ2Result:
    candidates_csv: Path
    funnel_stats_json: Path
    report_md: Path
    n_candidates: int


def run_rq2(config: RQ2Config) -> RQ2Result:
    run_date = config.run_date or date.today()
    start = (run_date - timedelta(days=config.announcement_lookback_days)).isoformat()
    end = run_date.isoformat()

    stats: dict = {"steps": [], "metadata": {
        "run_date": run_date.isoformat(),
        "announcement_window": f"{start} ~ {end}",
        "min_confirmation_score": config.min_confirmation_score,
        "smoke": config.smoke,
    }}

    t0 = time.time()
    pool1 = step1_signal_pool(config.keywords, start, end)
    stats["steps"].append({"name": "step1_signal", "input": "-", "output": len(pool1),
                            "elapsed_s": round(time.time() - t0, 2)})

    t0 = time.time()
    pool2 = step2_industry_map(pool1, config.cache_dir, force_refresh=config.force_refresh)
    stats["steps"].append({"name": "step2_industry", "input": len(pool1), "output": len(pool2),
                            "elapsed_s": round(time.time() - t0, 2)})

    t0 = time.time()
    pool3 = step3_earnings_confirmation(
        pool2,
        lookback_quarters=config.lookback_quarters,
        min_confirmation_score=config.min_confirmation_score,
    )
    stats["steps"].append({"name": "step3_earnings", "input": len(pool2), "output": len(pool3),
                            "elapsed_s": round(time.time() - t0, 2)})

    t0 = time.time()
    pool4 = step4_valuation_tag(pool3, enabled=not config.smoke)
    stats["steps"].append({"name": "step4_valuation", "input": len(pool3), "output": len(pool4),
                            "elapsed_s": round(time.time() - t0, 2)})

    t0 = time.time()
    if config.skip_backtest:
        pool5 = pool4.copy()
    else:
        pool5 = step5_event_study(pool4)
    stats["steps"].append({"name": "step5_event_study", "input": len(pool4), "output": len(pool5),
                            "elapsed_s": round(time.time() - t0, 2),
                            "skipped": config.skip_backtest})

    paths = write_outputs(pool5, stats, config.output_dir, run_date)
    print(
        f"[rq2] run_date={run_date} smoke={config.smoke}: "
        f"step1={len(pool1)} step2={len(pool2)} step3={len(pool3)} step4={len(pool4)} "
        f"step5={len(pool5)} -> {paths['candidates']}"
    )
    return RQ2Result(
        candidates_csv=paths["candidates"],
        funnel_stats_json=paths["funnel_stats"],
        report_md=paths["report"],
        n_candidates=len(pool5),
    )


def validate_signal(config: RQ2Config) -> Path:
    run_date = config.run_date or date.today()
    if not PRICE_HIKE_TABLE_PATH.exists():
        raise FileNotFoundError(
            f"价格提价公告大表不存在: {PRICE_HIKE_TABLE_PATH}。先跑 fetch-announcements 抓数据。"
        )
    events_df = pd.read_csv(PRICE_HIKE_TABLE_PATH, encoding="utf-8-sig")
    samples_df, summary_df = validate_signal_historical(
        events_df,
        start_date=config.validation_start,
        end_date=config.validation_end,
    )
    md = render_signal_validation_md(
        samples_df, summary_df,
        start=config.validation_start, end=config.validation_end,
    )
    out_dir = Path(config.output_dir) / run_date.strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "signal_validation.md"
    md_path.write_text(md, encoding="utf-8")
    samples_path = out_dir / "signal_validation_samples.csv"
    samples_df.to_csv(samples_path, index=False, encoding="utf-8-sig")
    print(f"[rq2] signal validation: N={len(samples_df)} -> {md_path}")
    return md_path


def fetch_announcements(config: RQ2Config) -> Path:
    table = PRICE_HIKE_TABLE_PATH
    start_dt = date.fromisoformat(config.start)
    end_dt = date.fromisoformat(config.end if config.end != "today" else date.today().isoformat())
    segments = list(_iter_year_segments(start_dt, end_dt))
    total_new = 0
    for seg_start, seg_end in segments:
        df = search_price_announcements(
            keywords=config.keywords,
            start_date=seg_start.isoformat(),
            end_date=seg_end.isoformat(),
        )
        total_new += len(df)
        cache_announcements(df, table)
        print(f"[rq2] segment {seg_start} ~ {seg_end}: +{len(df)} rows")
    print(f"[rq2] announcements: {total_new} new rows across {len(segments)} segments -> {table}")
    return table


def _iter_year_segments(start: date, end: date):
    cur = start
    while cur <= end:
        year_end = date(cur.year, 12, 31)
        seg_end = min(year_end, end)
        yield cur, seg_end
        cur = date(cur.year + 1, 1, 1)


def fetch_financials(config: RQ2Config) -> list[Path]:
    if not config.codes:
        raise ValueError("fetch-financials 需要 --codes 参数，例如 --codes 000792,600160")
    paths = RQ2CachePaths(base_dir=config.cache_dir)
    written: list[Path] = []
    for code in config.codes:
        df = fetch_quarterly_financials(code, lookback_quarters=config.lookback_quarters)
        target = cache_financials(code, df, paths.financials_dir)
        confirmation = check_earnings_confirmation(df)
        print(
            f"[rq2] financials {code}: {len(df)} rows -> {target}; "
            f"score={confirmation['confirmation_score']}/4 "
            f"(gm_rising={confirmation['gross_margin_rising']}, "
            f"rev_yoy={confirmation['revenue_growing']}, "
            f"dnrnp_yoy={confirmation['dnrnp_growing']}, "
            f"ocf={confirmation['ocf_healthy']})"
        )
        written.append(target)
    return written
