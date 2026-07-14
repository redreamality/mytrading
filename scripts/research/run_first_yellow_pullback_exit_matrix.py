from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.report import generate_json_report
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy

from first_yellow_pullback_research_profiles import (
    ENTRY_PARAMS,
    profile_params,
    select_profiles,
)
from first_yellow_pullback_research_windows import select_windows
from first_yellow_pullback_research_metrics import research_metrics
from first_yellow_pullback_research_report import write_research_outputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Research first-yellow-pullback exits.")
    parser.add_argument("--stage", choices=["dev", "validation", "all"], default="dev")
    parser.add_argument("--profiles", default="")
    parser.add_argument("--windows", default="")
    parser.add_argument("--mode", choices=["research", "portfolio"], default="research")
    parser.add_argument("--output", default="artifacts/backtest/first_yellow_pullback_exit_research")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--position-size", type=float)
    parser.add_argument("--resume", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    windows = select_windows(args.stage, args.windows)
    profiles = select_profiles(args.profiles)
    out_dir = Path(args.output) / args.stage / args.mode
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = _existing_rows(out_dir) if args.resume else []
    completed = {(row["profile"], row["window"]) for row in rows}
    print(f"loading data from {args.data_root}...", flush=True)
    data = normalize_input_dates(
        load_kline_data(
            MarketDataPaths(Path(args.data_root)),
            adjust="qfq",
            limit=(args.limit or None),
        )
    )
    all_days = collect_trading_days(
        data,
        parse_date(min(window[1] for window in windows)),
        parse_date(max(window[2] for window in windows)),
    )
    print(f"precomputing entry signals for {len(data)} stocks...", flush=True)
    entry_strategy = get_strategy("zhixing_first_yellow_pullback", **ENTRY_PARAMS)
    signal_index = build_signal_index(entry_strategy, data, all_days) or {}
    print(f"signals={sum(len(codes) for codes in signal_index.values())}", flush=True)
    metadata = _run_metadata(args, windows, profiles)
    for profile in profiles:
        params = profile_params(profile)
        strategy = get_strategy("zhixing_first_yellow_pullback", **params)
        for label, start, end, regime in windows:
            if (profile, label) in completed:
                continue
            window_days = _window_days(all_days, start, end)
            print(f"running {profile} {label} ({start}..{end})...", flush=True)
            result = BacktestEngine(_backtest_config(args)).run(
                strategy,
                data,
                start,
                end,
                trading_days=window_days,
                signal_index=signal_index,
            )
            path = out_dir / "reports" / profile / f"{label}.json"
            reason_counts = Counter(trade.reason_key or "unclassified" for trade in result.trades)
            signal_count = _signal_count(signal_index, window_days)
            row = _result_row(
                profile, label, start, end, regime, params, signal_count, result, path, reason_counts, args.mode
            )
            generate_json_report(
                metrics=result.metrics,
                strategy_name="zhixing_first_yellow_pullback",
                start_date=start,
                end_date=end,
                trades=[trade.to_dict() for trade in result.trades],
                output_path=path,
                equity_curve=result.equity_curve,
                metadata={
                    "profile": profile,
                    "params": params,
                    "regime": regime,
                    "mode": args.mode,
                    "signal_count": signal_count,
                },
            )
            rows.append(row)
            write_research_outputs(out_dir, rows, run_metadata=metadata)
            print(
                f"  sharpe={row['sharpe_ratio']:.2f} return={row['total_return']:.2%} "
                f"dd={row['max_drawdown']:.2%} trades={row['total_trades']}",
                flush=True,
            )
    return 0


def _window_days(all_days: list[date], start: str, end: str) -> list[date]:
    start_day, end_day = parse_date(start), parse_date(end)
    return [day for day in all_days if start_day <= day <= end_day]


def _signal_count(signal_index: dict[date, list[str]], days: list[date]) -> int:
    return sum(len(signal_index.get(day, [])) for day in days)


def _backtest_config(args: argparse.Namespace) -> BacktestConfig:
    return BacktestConfig(
        initial_capital=_initial_capital(args),
        max_positions=args.max_positions,
        position_size=_position_size(args),
        research_signal_mode=args.mode == "research",
    )


def _result_row(profile, label, start, end, regime, params, signal_count, result, path, reasons, mode) -> dict:
    metrics = research_metrics(result, mode)
    return {
        "profile": profile,
        "window": label,
        "start": start,
        "end": end,
        "regime": regime,
        "signal_count": signal_count,
        **metrics,
        "params_json": json.dumps(params, ensure_ascii=False, sort_keys=True),
        "exit_reasons_json": json.dumps(dict(reasons), ensure_ascii=False, sort_keys=True),
        "report_path": str(path),
    }


def _existing_rows(out_dir: Path) -> list[dict]:
    path = out_dir / "summary.json"
    if not path.exists():
        return []
    return list(json.loads(path.read_text(encoding="utf-8"))["windows"])


def _run_metadata(args, windows, profiles) -> dict:
    return {
        "stage": args.stage,
        "mode": args.mode,
        "initial_capital": _initial_capital(args),
        "max_positions": args.max_positions,
        "position_size": _position_size(args),
        "windows": [window[0] for window in windows],
        "profiles": profiles,
        "sharpe_basis": "zero_rf_daily" if args.mode == "research" else "engine_3pct_daily",
    }


def _position_size(args: argparse.Namespace) -> float:
    return args.position_size if args.position_size is not None else (0.001 if args.mode == "research" else 0.2)


def _initial_capital(args: argparse.Namespace) -> float:
    return args.initial_capital if args.initial_capital is not None else (10_000_000.0 if args.mode == "research" else 80_000.0)


if __name__ == "__main__":
    raise SystemExit(main())
