# ABOUTME: enrich-kline 子命令参数定义与执行逻辑。
"""enrich-kline CLI 子命令。"""
from __future__ import annotations

import argparse
from pathlib import Path

from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root


def add_enrich_kline_args(data_sub: argparse._SubParsersAction) -> None:
    parser = data_sub.add_parser("enrich-kline", help="Enrich existing daily kline CSVs with optional fields.")
    parser.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--start", default="", help="Optional start date for market fields.")
    parser.add_argument("--end", default="", help="Optional end date for market fields.")
    parser.add_argument("--workers", type=int, default=3, help="Concurrency for per-stock enrichment.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing optional fields.")
    parser.add_argument("--codes", default="", help="Comma-separated stock codes; default is all cached daily CSVs.")
    parser.add_argument("--offset", type=int, default=0, help="Skip this many codes before applying --limit.")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of codes to enrich (0 = no limit).")
    parser.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )


def run_enrich_kline(args: argparse.Namespace) -> int:
    from mytrading.market_data.kline_enrichment import enrich_kline_batch, list_existing_kline_codes

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    if args.codes and args.codes.strip():
        codes = [code.strip() for code in args.codes.split(",") if code.strip()]
    else:
        codes = list_existing_kline_codes(paths, adjust=args.adjust)
    if args.offset and int(args.offset) > 0:
        codes = codes[int(args.offset):]
    if args.limit and int(args.limit) > 0:
        codes = codes[: int(args.limit)]

    results, failed = enrich_kline_batch(
        codes=codes,
        paths=paths,
        adjust=args.adjust,
        workers=int(args.workers),
        start=(args.start or None),
        end=(args.end or None),
        force=bool(args.force),
    )
    ok = sum(1 for result in results if result.ok)
    updated = sum(1 for result in results if result.updated)
    market_updates = sum(result.market_updates for result in results)
    float_updates = sum(result.free_float_updates for result in results)
    print(
        "enrich-kline done: "
        f"total={len(results)} ok={ok} updated={updated} failed={len(failed)} "
        f"market_updates={market_updates} free_float_updates={float_updates} data_root={data_root}"
    )
    for result in [item for item in results if not item.ok][:10]:
        print(f"  FAILED {result.code}: {result.reason}")
    return 1 if failed else 0
