# ABOUTME: 数据导入子命令（import-stocktradebyz, fetch-mktcap）
"""数据导入相关 CLI 子命令执行逻辑。"""
from __future__ import annotations

import argparse
from pathlib import Path

from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.market_data.provenance import ProvenanceStore


def add_import_args(data_sub: argparse._SubParsersAction) -> None:
    """注册 import-stocktradebyz 和 fetch-mktcap 子命令参数。"""
    imp = data_sub.add_parser("import-stocktradebyz", help="One-time import legacy kline CSV into data_root.")
    imp.add_argument("--legacy-dir", required=True, help="Path to StockTradebyZ/data.")
    imp.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    imp.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )
    imp.add_argument("--overwrite", action="store_true", help="Overwrite existing imported files.")
    imp.add_argument("--limit", type=int, default=0, help="Limit number of files to process (0 = no limit).")

    mkt = data_sub.add_parser("fetch-mktcap", help="Fetch and persist CN equity market cap snapshot.")
    mkt.add_argument("--snapshot-date", default="today", help="Snapshot date (YYYYMMDD or 'today').")
    mkt.add_argument("--skip-if-recent", action="store_true", help="Reuse recent snapshot if within window.")
    mkt.add_argument("--max-age-days", type=int, default=30, help="Max age (days) for recent snapshot reuse.")
    mkt.add_argument("--force-refresh", action="store_true", help="Force refresh snapshot even if cache exists.")
    mkt.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )


def run_import_stocktradebyz(args: argparse.Namespace) -> int:
    """执行 import-stocktradebyz 子命令。"""
    from mytrading.market_data.legacy_import import import_stocktradebyz_kline

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)
    res = import_stocktradebyz_kline(
        legacy_dir=Path(args.legacy_dir),
        paths=paths,
        prov=prov,
        adjust=args.adjust,
        overwrite=bool(args.overwrite),
        limit=(args.limit if args.limit and args.limit > 0 else None),
    )
    print(
        f"Imported {res.imported} files, skipped {res.skipped}, failed {res.failed}. data_root={data_root}"
    )
    return 0


def run_fetch_mktcap(args: argparse.Namespace) -> int:
    """执行 fetch-mktcap 子命令。"""
    from mytrading.market_data.mktcap import fetch_mktcap_snapshot

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)
    df, used_date, src = fetch_mktcap_snapshot(
        paths=paths,
        prov=prov,
        snapshot_date=args.snapshot_date,
        skip_if_recent=bool(args.skip_if_recent),
        max_age_days=int(args.max_age_days),
        force_refresh=bool(args.force_refresh),
    )
    print(f"mktcap snapshot {used_date} rows={len(df)} source={src} data_root={data_root}")
    return 0
