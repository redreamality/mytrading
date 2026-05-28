from __future__ import annotations

import argparse
from pathlib import Path

from rq2.paths import DEFAULT_CACHE_DIR, DEFAULT_OUTPUT_DIR
from rq2.pipeline import (
    RQ2Config,
    fetch_announcements,
    fetch_financials,
    run_rq2,
    validate_signal,
)
from rq2.sources.juchao import DEFAULT_KEYWORDS


def _add_common_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--start", default="2024-01-01", help="起始日期 (YYYY-MM-DD).")
    p.add_argument("--end", default="today", help="结束日期 (YYYY-MM-DD 或 'today').")
    p.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR), help="缓存目录.")
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="输出目录.")
    p.add_argument("--force-refresh", action="store_true", help="忽略缓存重新抓取.")
    p.add_argument(
        "--symbols",
        default="",
        help="逗号分隔的股票代码列表 (留空 = 全市场).",
    )
    p.add_argument(
        "--keywords",
        default=",".join(DEFAULT_KEYWORDS),
        help="逗号分隔的公告标题关键词 (仅 fetch-announcements / run 使用).",
    )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="rq2",
        description="RQ2 涨价品种 × 财报印证漏斗。",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    run_parser = sub.add_parser("run", help="跑完整 4 步漏斗主流程。")
    _add_common_args(run_parser)
    run_parser.add_argument("--smoke", action="store_true", help="跳过 Step4 估值查询，加快流程。")
    run_parser.add_argument(
        "--min-confirmation-score",
        type=int,
        default=3,
        help="财报印证最小分数 (0-4，默认 3).",
    )
    run_parser.add_argument(
        "--announcement-lookback-days",
        type=int,
        default=540,
        help="公告回看窗口天数 (默认 540，约 17 个月).",
    )
    run_parser.add_argument(
        "--skip-backtest",
        action="store_true",
        help="跳过 Step5 事件研究 (拉 K 线慢时可用)。",
    )

    validate = sub.add_parser("validate-signal", help="跑历史提价信号统计验证 (Layer 2)。")
    _add_common_args(validate)
    validate.add_argument(
        "--validation-start",
        default="2016-07-01",
        help="信号验证起始日 (默认 2016-07-01，对齐沪深300 本地数据起点).",
    )
    validate.add_argument(
        "--validation-end",
        default="2024-12-31",
        help="信号验证结束日 (默认 2024-12-31).",
    )

    _add_common_args(sub.add_parser("build-industry-profile",
        help="基于 N=298 大表构建行业 alpha tier 档案."))
    _add_common_args(sub.add_parser("walkforward-validate",
        help="对 N=298 大表倒推漏斗 + 按 recommendation 分组验证 D+60 alpha."))
    _add_common_args(sub.add_parser("strict-walkforward",
        help="5 fold 严格 OOS walk-forward (2020-2024)."))
    _add_common_args(sub.add_parser("fetch-announcements", help="只跑巨潮公告抓取。"))
    financials = sub.add_parser("fetch-financials", help="只跑 akshare 财报补全。")
    _add_common_args(financials)
    financials.add_argument(
        "--codes",
        default="",
        help="逗号分隔的股票代码列表 (例如 000792,600160).",
    )
    financials.add_argument(
        "--lookback",
        type=int,
        default=6,
        help="回看的季度数 (默认 6).",
    )

    return parser.parse_args(argv)


def _build_config(args: argparse.Namespace) -> RQ2Config:
    keywords = tuple(k.strip() for k in args.keywords.split(",") if k.strip())
    codes = tuple(c.strip() for c in getattr(args, "codes", "").split(",") if c.strip())
    return RQ2Config(
        start=args.start,
        end=args.end,
        cache_dir=Path(args.cache_dir),
        output_dir=Path(args.output_dir),
        force_refresh=args.force_refresh,
        symbols=tuple(s.strip() for s in args.symbols.split(",") if s.strip()),
        keywords=keywords or DEFAULT_KEYWORDS,
        codes=codes,
        lookback_quarters=getattr(args, "lookback", 6),
        announcement_lookback_days=getattr(args, "announcement_lookback_days", 540),
        min_confirmation_score=getattr(args, "min_confirmation_score", 3),
        smoke=getattr(args, "smoke", False),
        skip_backtest=getattr(args, "skip_backtest", False),
        validation_start=getattr(args, "validation_start", "2016-07-01"),
        validation_end=getattr(args, "validation_end", "2024-12-31"),
    )


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    cfg = _build_config(args)

    if args.cmd == "run":
        run_rq2(cfg)
        return 0
    if args.cmd == "fetch-announcements":
        fetch_announcements(cfg)
        return 0
    if args.cmd == "fetch-financials":
        fetch_financials(cfg)
        return 0
    if args.cmd == "validate-signal":
        validate_signal(cfg)
        return 0
    if args.cmd == "build-industry-profile":
        from rq2.cli_handlers import build_industry_profile
        build_industry_profile(cfg)
        return 0
    if args.cmd == "walkforward-validate":
        from rq2.cli_handlers import run_walkforward
        run_walkforward(cfg)
        return 0
    if args.cmd == "strict-walkforward":
        from rq2.cli_handlers import run_strict_walkforward
        run_strict_walkforward(cfg)
        return 0

    raise ValueError(f"Unknown command: {args.cmd}")
