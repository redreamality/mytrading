# ABOUTME: CLI 主入口模块，负责数据、选股和回测命令分发。
"""mytrading 命令行主入口。

提供以下子命令：
- ``select``: 运行选股策略
- ``backtest``: 运行策略回测
- ``data``: 市场数据管理（导入、获取、同步）

Usage::

    uv run python -m mytrading select --strategy bbi_kdj
    uv run python -m mytrading backtest --strategy bbi_kdj --start 2024-01-01 --end 2024-06-30
    uv run python -m mytrading data sync --all
"""
from __future__ import annotations

import argparse
import logging
import unicodedata
from pathlib import Path

from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.strategies import list_strategies

from mytrading.cli.data_import import add_import_args, run_import_stocktradebyz, run_fetch_mktcap
from mytrading.cli.data_enrich_kline import add_enrich_kline_args, run_enrich_kline
from mytrading.cli.data_fetch_active_market import add_fetch_active_market_args, run_fetch_active_market
from mytrading.cli.data_fetch_kline import add_fetch_kline_args, run_fetch_kline
from mytrading.cli.data_fetch import add_fetch_args, run_fetch_financial, run_fetch_index, run_fetch_weekly, run_fetch_sector
from mytrading.cli.data_sync import add_sync_args, run_sync
from mytrading.cli.decision import add_decision_args, run_decision
from mytrading.cli.select import run_selection
from mytrading.cli.backtest import run_backtest


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(prog="mytrading", description="mytrading utilities.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # ---- select ---- #
    sel = sub.add_parser("select", help="Run stock selection strategies.")
    sel.add_argument("--strategy", default="", help=f"Strategy name. Available: {list_strategies()}")
    sel.add_argument("--date", default="today", help="Selection date (YYYY-MM-DD, YYYYMMDD, or 'today').")
    sel.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    sel.add_argument("--output", default="", help="Output directory for results.")
    sel.add_argument("--workers", type=int, default=4, help="Parallel workers.")
    sel.add_argument("--limit", type=int, default=0, help="Limit stocks (0 = no limit).")
    sel.add_argument("--data-root", default="",
                     help=f"Market data root (default: env {DATA_ROOT_ENV} or ./data).")

    # ---- decision ---- #
    add_decision_args(sub)

    # ---- backtest ---- #
    bt = sub.add_parser("backtest", help="Run strategy backtest.")
    bt.add_argument("--strategy", required=True, help=f"Strategy name. Available: {list_strategies()}")
    bt.add_argument("--start", required=True, help="Start date.")
    bt.add_argument("--end", required=True, help="End date.")
    bt.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    bt.add_argument("--output", default="", help="Output directory.")
    bt.add_argument("--limit", type=int, default=0, help="Limit stocks (0 = no limit).")
    bt.add_argument("--initial-capital", type=float, default=100000.0)
    bt.add_argument("--max-positions", type=int, default=5)
    bt.add_argument("--position-size", type=float, default=0.2)
    bt.add_argument("--holding-days", type=int, default=5)
    bt.add_argument("--stop-loss", type=float, default=0, help="Stop loss %% (0 = disabled).")
    bt.add_argument("--take-profit", type=float, default=0, help="Take profit %% (0 = disabled).")
    bt.add_argument("--research-signal-mode", action="store_true",
                    help="Ignore position and cash limits for signal research.")
    bt.add_argument("--confirm-signals", default="", help="Comma-separated auxiliary confirmation strategies.")
    bt.add_argument("--confirm-lookback-days", type=int, default=0, help="Trading-day lookback for confirmation.")
    bt.add_argument("--data-root", default="",
                     help=f"Market data root (default: env {DATA_ROOT_ENV} or ./data).")

    # ---- data ---- #
    data = sub.add_parser("data", help="Market data utilities.")
    data_sub = data.add_subparsers(dest="data_cmd", required=True)
    add_import_args(data_sub)
    add_enrich_kline_args(data_sub)
    add_fetch_kline_args(data_sub)
    add_fetch_active_market_args(data_sub)
    add_fetch_args(data_sub)
    add_sync_args(data_sub)

    return parser.parse_args(argv)


_DATA_DISPATCH = {
    "import-stocktradebyz": run_import_stocktradebyz,
    "fetch-mktcap": run_fetch_mktcap,
    "enrich-kline": run_enrich_kline,
    "fetch-kline": run_fetch_kline,
    "fetch-active-market": run_fetch_active_market,
    "fetch-financial": run_fetch_financial,
    "fetch-index": run_fetch_index,
    "fetch-weekly": run_fetch_weekly,
    "fetch-sector": run_fetch_sector,
    "sync": run_sync,
}


def _run_select(args: argparse.Namespace) -> int:
    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    strategies = None
    if args.strategy and args.strategy.strip():
        strategies = [s.strip() for s in args.strategy.split(",") if s.strip()]
    output_dir = Path(args.output) if args.output else (data_root.parent / "artifacts" / "selection")

    results, consolidated = run_selection(
        paths=paths, strategies=strategies, select_date=args.date,
        adjust=args.adjust, output_dir=output_dir, workers=int(args.workers),
        limit=(int(args.limit) if args.limit and int(args.limit) > 0 else None),
    )
    print(f"\n选股完成: {args.date}, {len(results)} 个策略")
    for r in results:
        print(f"  {r.strategy_alias} ({r.strategy}): {len(r.picks)} 只")
    if consolidated:
        _print_consolidated(consolidated)
    print(f"\ndata_root={data_root}")
    return 0


def _print_consolidated(consolidated: list[dict]) -> None:
    def _dw(s: str) -> int:
        return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)

    def _pad(s: str, w: int) -> str:
        return s + " " * max(0, w - _dw(s))

    print(f"\n共选出 {len(consolidated)} 只股票（按盈亏比降序）:")
    print(f"  {'#':>3}  {_pad('名称', 10)}  {'代码':<8}  {_pad('选择器', 16)}  {'止损':>8}  {'盈亏比':>8}  {'市值(亿)':>10}")
    print(f"  {'---':>3}  {'-'*10}  {'-'*8}  {'-'*16}  {'-'*8}  {'-'*8}  {'-'*10}")
    for i, row in enumerate(consolidated[:30], 1):
        name = row["股票名称"][:5]
        selector = row["选择器"][:8]
        print(
            f"  {i:>3}  {_pad(name, 10)}  {row['股票代码']:<8}  {_pad(selector, 16)}  "
            f"{(row.get('计划止损价') or 0):>8.2f}  {row['盈亏比']:>8.3f}  {row['市值(亿元)']:>10.2f}"
        )
    if len(consolidated) > 30:
        print(f"  ... 还有 {len(consolidated) - 30} 只，详见 CSV 文件")


def _run_backtest(args: argparse.Namespace) -> int:
    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    output_dir = Path(args.output) if args.output else (data_root.parent / "artifacts" / "backtest")

    result = run_backtest(
        paths=paths, strategy_name=args.strategy, start_date=args.start,
        end_date=args.end, adjust=args.adjust, output_dir=output_dir,
        limit=(int(args.limit) if args.limit and int(args.limit) > 0 else None),
        initial_capital=float(args.initial_capital),
        max_positions=int(args.max_positions),
        position_size=float(args.position_size),
        holding_days=int(args.holding_days),
        stop_loss=(float(args.stop_loss) if args.stop_loss > 0 else None),
        take_profit=(float(args.take_profit) if args.take_profit > 0 else None),
        research_signal_mode=bool(args.research_signal_mode),
        confirm_signals=str(args.confirm_signals or ""),
        confirm_lookback_days=int(args.confirm_lookback_days),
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


def main(argv: list[str] | None = None) -> int:
    """CLI 主入口函数。"""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args(argv)

    if args.cmd == "select":
        return _run_select(args)
    if args.cmd == "decision":
        return run_decision(args)
    if args.cmd == "backtest":
        return _run_backtest(args)
    if args.cmd == "data":
        handler = _DATA_DISPATCH.get(args.data_cmd)
        if handler:
            return handler(args)
        raise SystemExit(f"Unknown data subcommand: {args.data_cmd}")
    raise ValueError(f"Unknown command: {args.cmd}")
