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

from first_yellow_pullback_research_metrics import research_metrics
from first_yellow_pullback_regime_filter import allowed_regime_days
from first_yellow_pullback_regime_profiles import REGIME_PROFILES, regime_profile_params
from first_yellow_pullback_research_windows import select_windows
from first_yellow_pullback_research_report import write_research_outputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Research first-yellow-pullback market regimes.")
    parser.add_argument(
        "--stage",
        choices=["dev", "validation", "postselection", "all"],
        default="dev",
    )
    parser.add_argument("--profiles", default="")
    parser.add_argument("--windows", default="")
    parser.add_argument("--output", default="artifacts/backtest/first_yellow_pullback_regime_research")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    windows = select_windows(args.stage, args.windows, include_postselection=True)
    profiles = _profiles(args.profiles)
    out_dir = Path(args.output) / args.stage / "portfolio"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = _existing_rows(out_dir) if args.resume else []
    completed = {(row["profile"], row["window"]) for row in rows}
    paths = MarketDataPaths(Path(args.data_root))
    print(f"loading data from {args.data_root}...", flush=True)
    data = normalize_input_dates(load_kline_data(paths, adjust="qfq", limit=(args.limit or None)))
    all_days = collect_trading_days(
        data,
        parse_date(min(window[1] for window in windows)),
        parse_date(max(window[2] for window in windows)),
    )
    signal_cache: dict[str, dict[date, list[str]]] = {}
    metadata = _run_metadata(args, windows, profiles)
    for profile in profiles:
        if all((profile, window[0]) in completed for window in windows):
            continue
        definition = REGIME_PROFILES[profile]
        entry_name = definition["entry"]
        params = regime_profile_params(profile)
        strategy = get_strategy("zhixing_first_yellow_pullback", **params)
        if entry_name not in signal_cache:
            print(f"precomputing {entry_name}...", flush=True)
            signal_cache[entry_name] = build_signal_index(strategy, data, all_days) or {}
        raw_index = signal_cache[entry_name]
        signal_index = _apply_gate(raw_index, paths, all_days, definition)
        profile_params = {**params, "market_gate": definition}
        print(f"{profile} signals={sum(len(codes) for codes in signal_index.values())}", flush=True)
        for label, start, end, regime in windows:
            if (profile, label) in completed:
                continue
            window_days = _window_days(all_days, start, end)
            print(f"running {profile} {label}...", flush=True)
            result = BacktestEngine(BacktestConfig(initial_capital=80_000.0)).run(
                strategy, data, start, end, trading_days=window_days, signal_index=signal_index
            )
            reasons = Counter(trade.reason_key or "unclassified" for trade in result.trades)
            signal_count = sum(len(signal_index.get(day, [])) for day in window_days)
            path = out_dir / "reports" / profile / f"{label}.json"
            row = _result_row(
                profile, label, start, end, regime, profile_params, signal_count, result, path, reasons
            )
            generate_json_report(
                metrics=result.metrics,
                strategy_name="zhixing_first_yellow_pullback",
                start_date=start,
                end_date=end,
                trades=[trade.to_dict() for trade in result.trades],
                output_path=path,
                equity_curve=result.equity_curve,
                metadata={"profile": profile, "params": profile_params, "regime": regime},
            )
            rows.append(row)
            write_research_outputs(out_dir, rows, run_metadata=metadata)
            print(
                f"  sharpe={row['sharpe_ratio']:.2f} return={row['total_return']:.2%} "
                f"dd={row['max_drawdown']:.2%} trades={row['total_trades']}",
                flush=True,
            )
    return 0


def _apply_gate(signal_index, paths: MarketDataPaths, all_days: list[date], definition: dict):
    allowed = allowed_regime_days(
        paths,
        all_days,
        block_regimes=definition["block_regimes"],
        bull_start_threshold=float(definition.get("bull", 0.04)),
        bear_start_threshold=float(definition.get("bear", -0.023)),
    )
    return {day: codes for day, codes in signal_index.items() if day in allowed}


def _profiles(raw: str) -> list[str]:
    names = [item.strip() for item in raw.split(",") if item.strip()] or list(REGIME_PROFILES)
    unknown = set(names) - set(REGIME_PROFILES)
    if unknown:
        raise ValueError(f"unknown profiles: {sorted(unknown)}")
    return names


def _window_days(all_days: list[date], start: str, end: str) -> list[date]:
    start_day, end_day = parse_date(start), parse_date(end)
    return [day for day in all_days if start_day <= day <= end_day]


def _result_row(profile, label, start, end, regime, params, count, result, path, reasons) -> dict:
    return {
        "profile": profile,
        "window": label,
        "start": start,
        "end": end,
        "regime": regime,
        "signal_count": count,
        **research_metrics(result, "portfolio"),
        "params_json": json.dumps(params, ensure_ascii=False, sort_keys=True),
        "exit_reasons_json": json.dumps(dict(reasons), ensure_ascii=False, sort_keys=True),
        "report_path": str(path),
    }


def _existing_rows(out_dir: Path) -> list[dict]:
    path = out_dir / "summary.json"
    return [] if not path.exists() else list(json.loads(path.read_text(encoding="utf-8"))["windows"])


def _run_metadata(args, windows, profiles) -> dict:
    return {
        "stage": args.stage,
        "mode": "portfolio",
        "initial_capital": 80_000.0,
        "max_positions": 5,
        "position_size": 0.2,
        "windows": [window[0] for window in windows],
        "profiles": profiles,
        "sharpe_basis": "engine_3pct_daily",
    }


if __name__ == "__main__":
    raise SystemExit(main())
