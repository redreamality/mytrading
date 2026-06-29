from __future__ import annotations

import argparse
from pathlib import Path

from mytrading.market_data.active_market_client import AUTH_FRAME_ENV
from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.market_data.provenance import ProvenanceStore


def add_fetch_active_market_args(data_sub: argparse._SubParsersAction) -> None:
    parser = data_sub.add_parser("fetch-active-market", help="Fetch 0AMV active market value daily K data.")
    parser.add_argument("--full-history", action="store_true", help="Rebuild full 0AMV daily history.")
    parser.add_argument("--remote", default="", help="Comma-separated TCP server candidates.")
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--auth-frame", default="", help=f"Auth frame path; defaults to env {AUTH_FRAME_ENV}.")
    parser.add_argument("--connect-timeout", type=float, default=5.0)
    parser.add_argument("--auth-timeout", type=float, default=2.0)
    parser.add_argument("--query-timeout", type=float, default=8.0)
    parser.add_argument("--page-size", type=int, default=550)
    parser.add_argument("--page-sleep", type=float, default=0.15)
    parser.add_argument("--max-pages", type=int, default=100)
    parser.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )


def run_fetch_active_market(args: argparse.Namespace) -> int:
    from mytrading.market_data.active_market_regime import (
        format_active_market_regime_summary,
        load_active_market_regime_state,
    )
    from mytrading.market_data.active_market_value import fetch_active_market_value_daily

    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)
    df, source = fetch_active_market_value_daily(
        paths=paths,
        prov=prov,
        full_history=bool(args.full_history),
        auth_frame=Path(args.auth_frame) if args.auth_frame else None,
        remotes=args.remote or None,
        port=int(args.port),
        connect_timeout=float(args.connect_timeout),
        auth_timeout=float(args.auth_timeout),
        query_timeout=float(args.query_timeout),
        page_size=int(args.page_size),
        page_sleep=float(args.page_sleep),
        max_pages=int(args.max_pages),
    )
    latest = str(df["date"].max()) if not df.empty else "none"
    state = load_active_market_regime_state(paths)
    regime = "" if state is None else f" {format_active_market_regime_summary(state)}"
    print(
        "fetch-active-market done: "
        f"rows={len(df)} latest={latest} source={source} "
        f"path={paths.active_market_value_daily_path} data_root={data_root}{regime}"
    )
    return 0
