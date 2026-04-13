from __future__ import annotations

import argparse
from pathlib import Path

from rq1.pipeline import RQ1Config, run_rq1


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="rq1", description="RQ1 research pipeline runner.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="Fetch data, analyze, and generate report.")
    run.add_argument("--start", default="2003-01-01", help="Start date (YYYY-MM-DD).")
    run.add_argument("--end", default="today", help="End date (YYYY-MM-DD or 'today').")
    run.add_argument("--ma-short", type=int, default=5)
    run.add_argument("--ma-long", type=int, default=20)
    run.add_argument("--min-segment-days", type=int, default=20)
    run.add_argument("--merge-gap-days", type=int, default=0)
    run.add_argument("--top-n", type=int, default=10, help="Top N industries to plot per segment.")
    run.add_argument("--max-segments", type=int, default=0, help="Limit number of segments (0 = no limit).")
    run.add_argument("--force-refresh", action="store_true", help="Ignore cache and refetch data.")

    run.add_argument("--cache-dir", default="research/rq1/cache", help="Cache directory.")
    run.add_argument("--output-dir", default="research/rq1/output", help="Output directory.")

    run.add_argument(
        "--industries",
        default="",
        help="Comma-separated SW1 industry codes to analyze (e.g. 801010,801030). Empty = all SW1.",
    )

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    if args.cmd == "run":
        cfg = RQ1Config(
            start=args.start,
            end=args.end,
            ma_short=args.ma_short,
            ma_long=args.ma_long,
            min_segment_days=args.min_segment_days,
            merge_gap_days=args.merge_gap_days,
            top_n=args.top_n,
            max_segments=args.max_segments,
            force_refresh=args.force_refresh,
            cache_dir=Path(args.cache_dir),
            output_dir=Path(args.output_dir),
            industries=[s.strip() for s in args.industries.split(",") if s.strip()],
        )
        run_rq1(cfg)
        return 0

    raise ValueError(f"Unknown command: {args.cmd}")
