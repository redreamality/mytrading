# ABOUTME: CLI 主入口模块，提供 web/select/backtest/data 等子命令（Feature #1-#5, #126, #139）
"""mytrading 命令行主入口。

提供以下子命令：
- ``web``: 启动 FastAPI Web 服务（监听 127.0.0.1，可自动打开浏览器）
- ``select``: 运行选股策略
- ``backtest``: 运行策略回测
- ``data``: 市场数据管理（导入、获取、同步）

Usage::

    uv run python -m mytrading web [--port 18066] [--no-open]
    uv run python -m mytrading select --strategy bbi_kdj
    uv run python -m mytrading backtest --strategy bbi_kdj --start 2024-01-01 --end 2024-06-30
    uv run python -m mytrading data sync --all
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from mytrading.market_data.legacy_import import import_stocktradebyz_kline
from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.kline_fetch import fetch_kline_batch, load_failed_codes
from mytrading.market_data.mktcap import build_universe_from_mktcap, fetch_mktcap_snapshot
from mytrading.market_data.financial import fetch_financial_report, get_latest_report_date
from mytrading.market_data.index_fetch import fetch_index_daily, COMMON_INDICES
from mytrading.market_data.weekly import fetch_weekly_kline, fetch_weekly_batch
from mytrading.market_data.sector import (
    fetch_industry_list,
    fetch_concept_list,
    fetch_industry_constituents,
    fetch_concept_constituents,
)
from mytrading.market_data.scheduler import (
    SyncConfig,
    run_sync,
    DAILY_TASKS,
    WEEKLY_TASKS,
    QUARTERLY_TASKS,
    ALL_TASKS,
)
from mytrading.cli.select import run_selection
from mytrading.cli.backtest import run_backtest
from mytrading.strategies import list_strategies


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """解析命令行参数，构建 web/select/backtest/data 子命令体系。

    Args:
        argv: 命令行参数列表。为 None 时读取 sys.argv。

    Returns:
        解析后的 argparse.Namespace 对象。
    """
    parser = argparse.ArgumentParser(prog="mytrading", description="mytrading utilities.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # -------------------- web -------------------- #
    web = sub.add_parser("web", help="Start the Web UI server.")
    web.add_argument("--port", type=int, default=18066, help="Port to listen on (default: 18066).")
    web.add_argument("--no-open", action="store_true", help="Do not auto-open browser.")

    data = sub.add_parser("data", help="Market data utilities.")
    data_sub = data.add_subparsers(dest="data_cmd", required=True)

    # -------------------- select -------------------- #
    sel = sub.add_parser("select", help="Run stock selection strategies.")
    sel.add_argument("--strategy", default="", help=f"Strategy name (comma-separated for multiple). Available: {list_strategies()}")
    sel.add_argument("--date", default="today", help="Selection date (YYYY-MM-DD, YYYYMMDD, or 'today').")
    sel.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    sel.add_argument("--output", default="", help="Output directory for results.")
    sel.add_argument("--workers", type=int, default=4, help="Parallel workers for strategy execution.")
    sel.add_argument("--limit", type=int, default=0, help="Limit number of stocks to process (0 = no limit).")
    sel.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    # -------------------- backtest -------------------- #
    bt = sub.add_parser("backtest", help="Run strategy backtest.")
    bt.add_argument("--strategy", required=True, help=f"Strategy name. Available: {list_strategies()}")
    bt.add_argument("--start", required=True, help="Backtest start date (YYYY-MM-DD or YYYYMMDD).")
    bt.add_argument("--end", required=True, help="Backtest end date (YYYY-MM-DD or YYYYMMDD).")
    bt.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    bt.add_argument("--output", default="", help="Output directory for reports.")
    bt.add_argument("--limit", type=int, default=0, help="Limit number of stocks to process (0 = no limit).")
    bt.add_argument("--initial-capital", type=float, default=100000.0, help="Initial capital.")
    bt.add_argument("--max-positions", type=int, default=5, help="Maximum number of positions.")
    bt.add_argument("--position-size", type=float, default=0.2, help="Position size as fraction of capital.")
    bt.add_argument("--holding-days", type=int, default=5, help="Default holding period in days.")
    bt.add_argument("--stop-loss", type=float, default=0, help="Stop loss percentage (0 = disabled).")
    bt.add_argument("--take-profit", type=float, default=0, help="Take profit percentage (0 = disabled).")
    bt.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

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

    # -------------------- fetch-financial -------------------- #
    ff = data_sub.add_parser("fetch-financial", help="Fetch quarterly financial report data.")
    ff.add_argument("--report-date", default="", help="Report date (YYYYMMDD, e.g., 20240930). If empty, fetches latest.")
    ff.add_argument("--latest", action="store_true", help="Fetch the latest available report.")
    ff.add_argument("--force-refresh", action="store_true", help="Force refresh even if cache exists.")
    ff.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    # -------------------- fetch-index -------------------- #
    fi = data_sub.add_parser("fetch-index", help="Fetch index daily OHLCV data.")
    fi.add_argument("--code", default="", help="Index code (e.g., sh000001, sz399001). If empty, fetches common indices.")
    fi.add_argument("--start", default="2019-01-01", help="Start date (YYYY-MM-DD, YYYYMMDD, or 'today').")
    fi.add_argument("--end", default="today", help="End date (YYYY-MM-DD, YYYYMMDD, or 'today').")
    fi.add_argument("--force-refresh", action="store_true", help="Force refresh even if cache exists.")
    fi.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    # -------------------- fetch-weekly -------------------- #
    fw = data_sub.add_parser("fetch-weekly", help="Fetch weekly kline data.")
    fw.add_argument("--codes", default="", help="Comma-separated stock codes.")
    fw.add_argument("--start", default="2019-01-01", help="Start date (YYYY-MM-DD, YYYYMMDD, or 'today').")
    fw.add_argument("--end", default="today", help="End date (YYYY-MM-DD, YYYYMMDD, or 'today').")
    fw.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    fw.add_argument("--force-refresh", action="store_true", help="Force refresh even if cache exists.")
    fw.add_argument("--no-daily-fallback", action="store_true", help="Disable fallback to daily aggregation.")
    fw.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    # -------------------- fetch-sector -------------------- #
    fs = data_sub.add_parser("fetch-sector", help="Fetch sector/board data (industry and concept).")
    fs.add_argument("--type", default="all", choices=["industry", "concept", "all"], help="Sector type to fetch.")
    fs.add_argument("--name", default="", help="Specific sector name to fetch constituents for.")
    fs.add_argument("--force-refresh", action="store_true", help="Force refresh even if cache exists.")
    fs.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    # -------------------- sync -------------------- #
    sy = data_sub.add_parser("sync", help="Sync data with recommended update frequencies.")
    sy.add_argument("--daily", action="store_true", help="Run daily tasks (mktcap, kline, index).")
    sy.add_argument("--weekly", action="store_true", help="Run weekly tasks (weekly kline, sector lists).")
    sy.add_argument("--quarterly", action="store_true", help="Run quarterly tasks (financial reports).")
    sy.add_argument("--all", action="store_true", help="Run all tasks.")
    sy.add_argument("--start", default="2019-01-01", help="Start date for kline/index data.")
    sy.add_argument("--end", default="today", help="End date for kline/index data.")
    sy.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    sy.add_argument("--workers", type=int, default=3, help="Concurrency for kline fetch.")
    sy.add_argument("--min-mktcap", type=float, default=5e9, help="Min market cap for stock filtering.")
    sy.add_argument("--force-refresh", action="store_true", help="Force refresh all data.")
    sy.add_argument("--dry-run", action="store_true", help="Show what would be done without executing.")
    sy.add_argument(
        "--data-root",
        default="",
        help=f"Market data root directory (default: env {DATA_ROOT_ENV} or ./data).",
    )

    return parser.parse_args(argv)


def _run_web_server(args: argparse.Namespace) -> int:
    """启动 FastAPI Web 服务器。

    实现以下功能：
    - Feature #1: 启动信息输出（地址、关闭方式）
    - Feature #3/#126: 默认自动打开浏览器（--no-open 可禁用）
    - Feature #4: 端口占用检测并提示
    - Feature #5: Ctrl+C 优雅关闭（由 uvicorn 处理 SIGINT）
    - Feature #139: 仅监听 127.0.0.1（安全限制）

    Args:
        args: 包含 port 和 no_open 选项的命令行参数。

    Returns:
        退出码，0 表示正常退出，1 表示端口被占用。
    """
    import sys
    import webbrowser

    from web.backend.main import check_port_available, create_app

    host = "127.0.0.1"
    port = int(args.port)

    # Feature 4: Check port availability
    if not check_port_available(host, port):
        print(f"端口 {port} 已被占用，请使用 --port 指定其他端口", file=sys.stderr)
        return 1

    app = create_app()

    # Feature 1: Print startup info
    url = f"http://{host}:{port}"
    print(f"mytrading Web 服务启动中...")
    print(f"  访问地址: {url}")
    print(f"  关闭方式: Ctrl+C")

    # Feature 3: Auto-open browser (unless --no-open)
    if not args.no_open:
        webbrowser.open(url)

    # Feature 5: Graceful shutdown via Ctrl+C (uvicorn handles SIGINT)
    import uvicorn

    uvicorn.run(app, host=host, port=port, log_level="info")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI 主入口函数，根据子命令分发到对应处理逻辑。

    Args:
        argv: 命令行参数列表。为 None 时读取 sys.argv。

    Returns:
        退出码，0 表示成功，非 0 表示失败。
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args(argv)

    if args.cmd == "web":
        return _run_web_server(args)

    if args.cmd == "select":
        data_root = Path(args.data_root) if args.data_root else default_data_root()
        paths = MarketDataPaths(data_root)

        strategies = None
        if args.strategy and args.strategy.strip():
            strategies = [s.strip() for s in args.strategy.split(",") if s.strip()]

        output_dir = Path(args.output) if args.output else (data_root.parent / "output" / "selection")

        results, consolidated = run_selection(
            paths=paths,
            strategies=strategies,
            select_date=args.date,
            adjust=args.adjust,
            output_dir=output_dir,
            workers=int(args.workers),
            limit=(int(args.limit) if args.limit and int(args.limit) > 0 else None),
        )

        print(f"\n选股完成: {args.date}, {len(results)} 个策略")
        for r in results:
            print(f"  {r.strategy_alias} ({r.strategy}): {len(r.picks)} 只")

        if consolidated:
            import unicodedata

            def _display_width(s: str) -> int:
                return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)

            def _pad(s: str, width: int) -> str:
                return s + " " * max(0, width - _display_width(s))

            print(f"\n共选出 {len(consolidated)} 只股票（按盈亏比降序）:")
            print(f"  {'#':>3}  {_pad('名称', 10)}  {'代码':<8}  {_pad('选择器', 16)}  {'盈亏比':>8}  {'市值(亿)':>10}")
            print(f"  {'---':>3}  {'-'*10}  {'-'*8}  {'-'*16}  {'-'*8}  {'-'*10}")
            for i, row in enumerate(consolidated[:30], 1):
                name = row["股票名称"][:5]
                selector = row["选择器"][:8]
                print(
                    f"  {i:>3}  {_pad(name, 10)}  {row['股票代码']:<8}  {_pad(selector, 16)}  "
                    f"{row['盈亏比']:>8.3f}  {row['市值(亿元)']:>10.2f}"
                )
            if len(consolidated) > 30:
                print(f"  ... 还有 {len(consolidated) - 30} 只，详见 CSV 文件")
        print(f"\ndata_root={data_root}")
        return 0

    if args.cmd == "backtest":
        data_root = Path(args.data_root) if args.data_root else default_data_root()
        paths = MarketDataPaths(data_root)

        output_dir = Path(args.output) if args.output else (data_root.parent / "output" / "backtest")

        result = run_backtest(
            paths=paths,
            strategy_name=args.strategy,
            start_date=args.start,
            end_date=args.end,
            adjust=args.adjust,
            output_dir=output_dir,
            limit=(int(args.limit) if args.limit and int(args.limit) > 0 else None),
            initial_capital=float(args.initial_capital),
            max_positions=int(args.max_positions),
            position_size=float(args.position_size),
            holding_days=int(args.holding_days),
            stop_loss=(float(args.stop_loss) if args.stop_loss > 0 else None),
            take_profit=(float(args.take_profit) if args.take_profit > 0 else None),
        )

        m = result.metrics
        print(f"\nBacktest complete: {result.strategy_name}")
        print(f"  Period: {result.start_date} ~ {result.end_date}")
        print(f"  Total Return: {m.total_return * 100:.2f}%")
        print(f"  Annualized Return: {m.annualized_return * 100:.2f}%")
        print(f"  Win Rate: {m.win_rate * 100:.2f}%")
        print(f"  Max Drawdown: {m.max_drawdown * 100:.2f}%")
        print(f"  Sharpe Ratio: {m.sharpe_ratio:.2f}")
        print(f"  Total Trades: {m.total_trades}")
        print(f"data_root={data_root}")
        return 0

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

        if args.data_cmd == "fetch-financial":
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
                paths=paths,
                prov=prov,
                report_date=report_date,
                force_refresh=bool(args.force_refresh),
            )
            print(f"fetch-financial done: report_date={report_date} rows={len(df)} source={src} data_root={data_root}")
            return 0

        if args.data_cmd == "fetch-index":
            data_root = Path(args.data_root) if args.data_root else default_data_root()
            paths = MarketDataPaths(data_root)
            prov = ProvenanceStore(paths.provenance_path)

            code = args.code.strip()
            if code:
                # Fetch single index
                df, src = fetch_index_daily(
                    code=code,
                    start=args.start,
                    end=args.end,
                    paths=paths,
                    prov=prov,
                    force_refresh=bool(args.force_refresh),
                )
                print(f"fetch-index done: code={code} rows={len(df)} source={src} data_root={data_root}")
            else:
                # Fetch all common indices
                ok_count = 0
                for idx_code, idx_name in COMMON_INDICES.items():
                    try:
                        df, src = fetch_index_daily(
                            code=idx_code,
                            start=args.start,
                            end=args.end,
                            paths=paths,
                            prov=prov,
                            force_refresh=bool(args.force_refresh),
                        )
                        print(f"  {idx_code} ({idx_name}): rows={len(df)} source={src}")
                        ok_count += 1
                    except Exception as e:
                        print(f"  {idx_code} ({idx_name}): FAILED - {e}")
                print(f"fetch-index done: {ok_count}/{len(COMMON_INDICES)} indices fetched. data_root={data_root}")
            return 0

        if args.data_cmd == "fetch-weekly":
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
                codes=codes,
                start=args.start,
                end=args.end,
                adjust=args.adjust,
                paths=paths,
                prov=prov,
                force_refresh=bool(args.force_refresh),
                use_daily_fallback=not bool(args.no_daily_fallback),
            )
            ok = sum(1 for r in results if r.ok)
            print(f"fetch-weekly done: total={len(results)} ok={ok} failed={len(failed)} data_root={data_root}")
            return 0

        if args.data_cmd == "fetch-sector":
            data_root = Path(args.data_root) if args.data_root else default_data_root()
            paths = MarketDataPaths(data_root)
            prov = ProvenanceStore(paths.provenance_path)

            sector_type = args.type
            sector_name = args.name.strip()
            force_refresh = bool(args.force_refresh)

            if sector_name:
                # Fetch constituents for a specific sector
                if sector_type == "industry" or sector_type == "all":
                    try:
                        codes, src = fetch_industry_constituents(
                            industry=sector_name,
                            paths=paths,
                            prov=prov,
                            force_refresh=force_refresh,
                        )
                        print(f"Industry '{sector_name}': {len(codes)} stocks, source={src}")
                    except Exception as e:
                        print(f"Industry '{sector_name}': FAILED - {e}")

                if sector_type == "concept" or sector_type == "all":
                    try:
                        codes, src = fetch_concept_constituents(
                            concept=sector_name,
                            paths=paths,
                            prov=prov,
                            force_refresh=force_refresh,
                        )
                        print(f"Concept '{sector_name}': {len(codes)} stocks, source={src}")
                    except Exception as e:
                        print(f"Concept '{sector_name}': FAILED - {e}")
            else:
                # Fetch sector lists
                if sector_type == "industry" or sector_type == "all":
                    industries, src = fetch_industry_list(paths=paths, prov=prov, force_refresh=force_refresh)
                    print(f"Industry boards: {len(industries)} items, source={src}")

                if sector_type == "concept" or sector_type == "all":
                    concepts, src = fetch_concept_list(paths=paths, prov=prov, force_refresh=force_refresh)
                    print(f"Concept boards: {len(concepts)} items, source={src}")

            print(f"fetch-sector done. data_root={data_root}")
            return 0

        if args.data_cmd == "sync":
            data_root = Path(args.data_root) if args.data_root else default_data_root()
            paths = MarketDataPaths(data_root)
            prov = ProvenanceStore(paths.provenance_path)

            # Determine which tasks to run
            tasks = []
            if args.all:
                tasks = list(ALL_TASKS)
            else:
                if args.daily:
                    tasks.extend(DAILY_TASKS)
                if args.weekly:
                    tasks.extend(WEEKLY_TASKS)
                if args.quarterly:
                    tasks.extend(QUARTERLY_TASKS)

            # Default to daily if nothing specified
            if not tasks:
                tasks = list(DAILY_TASKS)

            # Remove duplicates while preserving order
            seen = set()
            unique_tasks = []
            for t in tasks:
                if t not in seen:
                    seen.add(t)
                    unique_tasks.append(t)
            tasks = unique_tasks

            config = SyncConfig(
                start_date=args.start,
                end_date=args.end,
                adjust=args.adjust,
                workers=int(args.workers),
                min_mktcap=float(args.min_mktcap),
                force_refresh=bool(args.force_refresh),
                dry_run=bool(args.dry_run),
            )

            print(f"Running sync tasks: {tasks}")
            if args.dry_run:
                print("[DRY RUN MODE]")

            report = run_sync(paths, prov, config, tasks)
            print(report.summary())
            print(f"data_root={data_root}")

            # Return non-zero if any task failed
            failed_count = sum(1 for r in report.results if not r.success)
            return 1 if failed_count > 0 else 0

        raise SystemExit(f"Unknown data subcommand: {args.data_cmd}")
    raise ValueError(f"Unknown command: {args.cmd}")
