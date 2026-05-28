from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from rq2.event_study import (
    render_signal_validation_md,
    validate_signal_historical,
)
from rq2.paths import PRICE_HIKE_TABLE_PATH


def run_signal_validation(
    output_dir: Path,
    validation_start: str,
    validation_end: str,
    *,
    run_date: date | None = None,
    table_path: Path = PRICE_HIKE_TABLE_PATH,
) -> Path:
    target_date = run_date or date.today()
    if not Path(table_path).exists():
        raise FileNotFoundError(
            f"价格提价公告大表不存在: {table_path}。先跑 fetch-announcements 抓数据。"
        )
    events_df = pd.read_csv(table_path, encoding="utf-8-sig")
    samples_df, summary_df = validate_signal_historical(
        events_df,
        start_date=validation_start,
        end_date=validation_end,
    )
    md = render_signal_validation_md(
        samples_df, summary_df,
        start=validation_start, end=validation_end,
    )
    out_dir = Path(output_dir) / target_date.strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "signal_validation.md"
    md_path.write_text(md, encoding="utf-8")
    samples_path = out_dir / "signal_validation_samples.csv"
    samples_df.to_csv(samples_path, index=False, encoding="utf-8-sig")
    print(f"[rq2] signal validation: N={len(samples_df)} -> {md_path}")
    return md_path
