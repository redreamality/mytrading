from __future__ import annotations

import logging
from pathlib import Path

from mytrading.close_decision import (
    build_candidates_for_strategies,
    build_close_decision,
    load_state_before,
    render_review_markdown,
    save_state,
)
from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.factors import build_market_regime_input, market_regime_from_payload
from mytrading.io_utils import ensure_dir, read_json, write_json
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.strategies import list_strategies

from mytrading.cli.select import _parse_date
from mytrading.close_decision.paper_ledger import export_session, load_session, prepare_session, post_session


logger = logging.getLogger(__name__)


def add_decision_args(subparsers) -> None:
    parser = subparsers.add_parser("decision", help="Run close decision workflow.")
    parser.add_argument("--strategy", default="", help="Strategy names, comma-separated.")
    parser.add_argument("--date", default="today", help="Decision date (YYYY-MM-DD, YYYYMMDD, or today).")
    parser.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--output", default="", help="Decision artifact root.")
    parser.add_argument("--portfolio-root", default="", help="Model portfolio state root.")
    parser.add_argument("--paper", action="store_true", help="独立模拟账户：结算上期计划并生成次日计划")
    parser.add_argument("--limit", type=int, default=0, help="Limit stocks (0 = no limit).")
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--position-size", type=float, default=0.2)
    parser.add_argument("--market-regime-file", default="", help="External red-layer JSON payload.")
    parser.add_argument("--market-regime-label", default="neutral", choices=["bull", "neutral", "bear"])
    parser.add_argument("--market-regime-score", type=float, default=None)
    parser.add_argument("--market-regime-source", default="manual")
    parser.add_argument("--market-max-exposure", type=float, default=None)
    parser.add_argument("--data-root", default="", help=f"Market data root (default: env {DATA_ROOT_ENV} or ./data).")


def run_decision(args) -> int:
    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    decision_date = _parse_date(args.date)
    paper = getattr(args, "paper", False)
    base = data_root.parent
    if paper and base.name == "selection_inputs":
        if data_root.name != decision_date.strftime("%Y%m%d"):
            raise ValueError("冻结行情日期与决策日期不符")
        base = base.parent.parent
    decision_root = Path(args.output) if args.output else (base / "artifacts" / "decision")
    portfolio_root = Path(args.portfolio_root) if args.portfolio_root else (base / "artifacts" / "portfolio")
    if paper:
        portfolio_root /= "paper"
        decision_root /= "paper"
        ledger = portfolio_root / f"{decision_date}.json"
        if ledger.exists():
            record = load_session(ledger, args)
            export_session(decision_root / decision_date.strftime("%Y%m%d"), record)
            print(f"已结算，沿用原账本: {ledger}")
            return 0

    logger.info(f"Loading kline data from {paths.kline_day_dir}...")
    data = load_kline_data(paths, adjust=args.adjust, limit=(args.limit if args.limit > 0 else None))
    if not data:
        raise ValueError("No kline data loaded")

    if paper:
        prior_state, record = prepare_session(portfolio_root, paths, decision_date, data, args)
    else:
        prior_state = load_state_before(portfolio_root, decision_date, float(args.initial_capital))
    strategies = _build_strategy_instances(args.strategy, paths)
    if paper and not strategies:
        raise ValueError("模拟账户没有可用策略")
    candidates = build_candidates_for_strategies(strategies=strategies, decision_date=decision_date, data=data)
    market_regime = _resolve_market_regime(args, decision_date)
    bundle, next_state = build_close_decision(
        decision_date=decision_date,
        candidates=candidates,
        state_before=prior_state,
        data=data,
        max_positions=int(args.max_positions),
        default_position_size=float(args.position_size),
        market_regime=market_regime,
    )
    bundle.market_status["strategy_metadata"] = _strategy_metadata(strategies)

    out_dir = ensure_dir(decision_root / decision_date.strftime("%Y%m%d"))
    review = render_review_markdown(bundle)
    if paper:
        post_session(ledger, record, bundle, review)
        export_session(out_dir, record)
        print(f"模拟账本: {ledger}")
    else:
        write_json(out_dir / "decision.json", bundle.to_dict())
        save_state(portfolio_root, next_state)
        (out_dir / "review.md").write_text(review, encoding="utf-8")

    print(f"\n日终决策完成: {decision_date.isoformat()}")
    print(f"  候选数: {len(candidates)}")
    print(f"  动作数: {len(bundle.actions)}")
    print(f"  红层状态: {market_regime.label} / allow_new_entries={market_regime.allow_new_entries}")
    print(f"  决策输出: {out_dir}")
    print(f"  模型组合: {portfolio_root}")
    return 0


def _build_strategy_instances(strategy_arg: str, paths: MarketDataPaths) -> list:
    config = load_strategies_config()
    available = list_strategies()
    if strategy_arg and strategy_arg.strip():
        requested = [item.strip() for item in strategy_arg.split(",") if item.strip()]
        to_run = [name for name in requested if name in available]
    else:
        to_run = [name for name in available if config.get(name, {}).get("enabled", True)]
    strategies = []
    for name in to_run:
        strategies.append(
            create_strategy_from_definition(
                name,
                config.get(name, {}),
                paths=paths,
            )
        )
    return strategies


def _strategy_metadata(strategies: list) -> dict:
    out = {}
    for strategy in strategies:
        out[strategy.name] = strategy.get_strategy_metadata()
    return out


def _resolve_market_regime(args, decision_date) -> object:
    if args.market_regime_file:
        payload = read_json(Path(args.market_regime_file))
        if "as_of_date" not in payload:
            payload["as_of_date"] = decision_date.isoformat()
        return market_regime_from_payload(payload)
    return build_market_regime_input(
        label=args.market_regime_label,
        source=args.market_regime_source,
        as_of_date=decision_date.isoformat(),
        score=args.market_regime_score,
        max_exposure=args.market_max_exposure,
    )
