# ABOUTME: 数据获取子命令（fetch-financial, fetch-index, fetch-weekly, fetch-sector）
"""数据获取相关 CLI 子命令（不含 fetch-kline，见 data_fetch_kline.py）。"""
from __future__ import annotations

import argparse
from pathlib import Path

from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.market_data.provenance import ProvenanceStore


def add_fetch_args(data_sub: argparse._SubParsersAction) -> None:
    """注册 fetch-financial / fetch-index / fetch-weekly / fetch-sector 子命令参数。"""
    ff = data_sub.add_parser("fetch-financial", help="Fetch quarterly financial report data.")
    ff.add_argument("--report-date", default="", help="Report date (YYYYMMDD). If empty, fetches latest.")
    ff.add_argument("--latest", action="store_true", help="Fetch the latest available report.")
    ff.add_argument("--force-refresh", action="store_true", help="Force refresh even if cache exists.")
    ff.add_argument(
        "--data-root", default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    fi = data_sub.add_parser("fetch-index", help="Fetch index daily OHLCV data.")
    fi.add_argument("--code", default="", help="Index code (e.g., sh000001). If empty, fetches common indices.")
    fi.add_argument("--start", default="2019-01-01", help="Start date.")
    fi.add_argument("--end", default="today", help="End date.")
    fi.add_argument("--force-refresh", action="store_true", help="Force refresh even if cache exists.")
    fi.add_argument(
        "--data-root", default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    fw = data_sub.add_parser("fetch-weekly", help="Fetch weekly kline data.")
    fw.add_argument("--codes", default="", help="Comma-separated stock codes.")
    fw.add_argument("--start", default="2019-01-01", help="Start date.")
    fw.add_argument("--end", default="today", help="End date.")
    fw.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    fw.add_argument("--force-refresh", action="store_true", help="Force refresh even if cache exists.")
    fw.add_argument("--no-daily-fallback", action="store_true", help="Disable fallback to daily aggregation.")
    fw.add_argument(
        "--data-root", default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    fs = data_sub.add_parser("fetch-sector", help="Fetch sector/board data (industry and concept).")
    fs.add_argument("--type", default="all", choices=["industry", "concept", "all"], help="Sector type.")
    fs.add_argument("--name", default="", help="Specific sector name to fetch constituents for.")
    fs.add_argument("--force-refresh", action="store_true", help="Force refresh even if cache exists.")
    fs.add_argument(
        "--data-root", default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )


def run_fetch_financial(args: argparse.Namespace) -> int:
    """执行 fetch-financial 子命令。"""
    from mytrading.market_data.financial import fetch_financial_report, get_latest_report_date

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    report_date = args.report_date.strip()
    if not report_date or args.latest:
        report_date = get_latest_report_date()
        if not report_date:
            print("Error: Could not determine latest report date.")
            return 1
        print(f"Using latest report date: {report_date}")

    df, src = fetch_financial_report(
        paths=paths, prov=prov, report_date=report_date,
        force_refresh=bool(args.force_refresh),
    )
    print(f"fetch-financial done: report_date={report_date} rows={len(df)} source={src} data_root={data_root}")
    return 0


def run_fetch_index(args: argparse.Namespace) -> int:
    """执行 fetch-index 子命令。"""
    from mytrading.market_data.index_batch import COMMON_INDICES
    from mytrading.market_data.index_fetch import fetch_index_daily

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    code = args.code.strip()
    if code:
        df, src = fetch_index_daily(
            code=code, start=args.start, end=args.end,
            paths=paths, prov=prov, force_refresh=bool(args.force_refresh),
        )
        print(f"fetch-index done: code={code} rows={len(df)} source={src} data_root={data_root}")
    else:
        ok_count = 0
        for idx_code, idx_name in COMMON_INDICES.items():
            try:
                df, src = fetch_index_daily(
                    code=idx_code, start=args.start, end=args.end,
                    paths=paths, prov=prov, force_refresh=bool(args.force_refresh),
                )
                print(f"  {idx_code} ({idx_name}): rows={len(df)} source={src}")
                ok_count += 1
            except Exception as e:
                print(f"  {idx_code} ({idx_name}): FAILED - {e}")
        print(f"fetch-index done: {ok_count}/{len(COMMON_INDICES)} indices fetched. data_root={data_root}")
    return 0


def run_fetch_weekly(args: argparse.Namespace) -> int:
    """执行 fetch-weekly 子命令。"""
    from mytrading.market_data.weekly_batch import fetch_weekly_batch

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    codes_str = args.codes.strip()
    if not codes_str:
        print("Error: --codes is required for fetch-weekly.")
        return 1
    codes = [c.strip() for c in codes_str.split(",") if c.strip()]
    if not codes:
        print("Error: No valid codes provided.")
        return 1

    results, failed = fetch_weekly_batch(
        codes=codes, start=args.start, end=args.end, adjust=args.adjust,
        paths=paths, prov=prov, force_refresh=bool(args.force_refresh),
        use_daily_fallback=not bool(args.no_daily_fallback),
    )
    ok = sum(1 for r in results if r.ok)
    print(f"fetch-weekly done: total={len(results)} ok={ok} failed={len(failed)} data_root={data_root}")
    return 0


def run_fetch_sector(args: argparse.Namespace) -> int:
    """执行 fetch-sector 子命令。"""
    from mytrading.market_data.sector import (
        fetch_industry_list, fetch_concept_list,
        fetch_industry_constituents, fetch_concept_constituents,
    )

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    sector_type = args.type
    sector_name = args.name.strip()
    force_refresh = bool(args.force_refresh)

    if sector_name:
        if sector_type in ("industry", "all"):
            try:
                codes, src = fetch_industry_constituents(
                    industry=sector_name, paths=paths, prov=prov, force_refresh=force_refresh,
                )
                print(f"Industry '{sector_name}': {len(codes)} stocks, source={src}")
            except Exception as e:
                print(f"Industry '{sector_name}': FAILED - {e}")
        if sector_type in ("concept", "all"):
            try:
                codes, src = fetch_concept_constituents(
                    concept=sector_name, paths=paths, prov=prov, force_refresh=force_refresh,
                )
                print(f"Concept '{sector_name}': {len(codes)} stocks, source={src}")
            except Exception as e:
                print(f"Concept '{sector_name}': FAILED - {e}")
    else:
        if sector_type in ("industry", "all"):
            industries, src = fetch_industry_list(paths=paths, prov=prov, force_refresh=force_refresh)
            print(f"Industry boards: {len(industries)} items, source={src}")
        if sector_type in ("concept", "all"):
            concepts, src = fetch_concept_list(paths=paths, prov=prov, force_refresh=force_refresh)
            print(f"Concept boards: {len(concepts)} items, source={src}")

    print(f"fetch-sector done. data_root={data_root}")
    return 0
