from __future__ import annotations

import argparse
from pathlib import Path

from mytrading.market_data.legacy_import import import_stocktradebyz_kline
from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.kline_fetch import fetch_kline_batch, load_failed_codes
from mytrading.market_data.mktcap import build_universe_from_mktcap, fetch_mktcap_snapshot


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="mytrading", description="mytrading utilities.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    data = sub.add_parser("data", help="Market data utilities.")
    data_sub = data.add_subparsers(dest="data_cmd", required=True)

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

    fk = data_sub.add_parser("fetch-kline", help="Fetch and persist CN equity daily kline data.")
    fk.add_argument("--start", default="2019-01-01", help="Start date (YYYY-MM-DD, YYYYMMDD, or 'today').")
    fk.add_argument("--end", default="today", help="End date (YYYY-MM-DD, YYYYMMDD, or 'today').")
    fk.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    fk.add_argument("--workers", type=int, default=3, help="Concurrency for per-stock fetch.")
    fk.add_argument("--force-update", action="store_true", help="Ignore cache and rewrite all outputs.")
    fk.add_argument("--no-incremental", action="store_true", help="Disable incremental merge behavior.")
    fk.add_argument("--max-null-ratio", type=float, default=0.3)
    fk.add_argument("--min-rows-threshold", type=int, default=50)

    fk.add_argument("--codes", default="", help="Comma-separated stock codes (overrides mktcap filtering).")
    fk.add_argument("--limit", type=int, default=0, help="Limit number of codes to fetch (0 = no limit).")
    fk.add_argument("--retry-failed-only", action="store_true", help="Only retry codes in failed list.")

    fk.add_argument("--min-mktcap", type=float, default=5e9, help="Min total market cap (CNY).")
    fk.add_argument("--max-mktcap", type=float, default=float("+inf"), help="Max total market cap (CNY).")
    fk.add_argument("--exclude-gem-star-bj", action="store_true", help="Exclude 30/68/8/4-prefix boards.")
    fk.add_argument("--mktcap-snapshot-date", default="today", help="Market cap snapshot date (YYYYMMDD or 'today').")
    fk.add_argument("--skip-mktcap-if-recent", action="store_true", help="Reuse recent snapshot if within window.")
    fk.add_argument("--mktcap-max-age-days", type=int, default=30)

    fk.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.cmd == "data":
        if args.data_cmd == "import-stocktradebyz":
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
        if args.data_cmd == "fetch-mktcap":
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
        if args.data_cmd == "fetch-kline":
            data_root = Path(args.data_root) if args.data_root else default_data_root()
            paths = MarketDataPaths(data_root)
            prov = ProvenanceStore(paths.provenance_path)

            codes: list[str] = []
            if args.retry_failed_only:
                codes = load_failed_codes(paths)
                if not codes:
                    print("No failed codes to retry.")
                    return 0
            elif args.codes and args.codes.strip():
                codes = [c.strip() for c in args.codes.split(",") if c.strip()]
            else:
                mktcap_df, used_date, mkt_src = fetch_mktcap_snapshot(
                    paths=paths,
                    prov=prov,
                    snapshot_date=args.mktcap_snapshot_date,
                    skip_if_recent=bool(args.skip_mktcap_if_recent),
                    max_age_days=int(args.mktcap_max_age_days),
                    force_refresh=False,
                )
                codes = build_universe_from_mktcap(
                    mktcap=mktcap_df,
                    min_mktcap=float(args.min_mktcap),
                    max_mktcap=float(args.max_mktcap),
                    exclude_gem_star_bj=bool(args.exclude_gem_star_bj),
                )
                prov.record(
                    f"universe/cn-equity/{used_date}",
                    {
                        "source": "mktcap",
                        "mktcap_source": mkt_src,
                        "snapshot_date": used_date,
                        "min_mktcap": float(args.min_mktcap),
                        "max_mktcap": float(args.max_mktcap),
                        "exclude_gem_star_bj": bool(args.exclude_gem_star_bj),
                        "count": int(len(codes)),
                    },
                )

            if args.limit and int(args.limit) > 0:
                codes = codes[: int(args.limit)]

            results, failed = fetch_kline_batch(
                codes=codes,
                start=args.start,
                end=args.end,
                adjust=args.adjust,
                paths=paths,
                prov=prov,
                workers=int(args.workers),
                force_update=bool(args.force_update),
                incremental=not bool(args.no_incremental),
                max_null_ratio=float(args.max_null_ratio),
                min_rows_threshold=int(args.min_rows_threshold),
            )
            ok = sum(1 for r in results if r.ok)
            updated = sum(1 for r in results if r.ok and r.updated)
            print(
                f"fetch-kline done: total={len(results)} ok={ok} updated={updated} failed={len(failed)} data_root={data_root}"
            )
            return 0
        raise SystemExit(f"Unknown data subcommand: {args.data_cmd}")
    raise ValueError(f"Unknown command: {args.cmd}")
