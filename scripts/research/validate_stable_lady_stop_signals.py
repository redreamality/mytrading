from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import pandas as pd

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.engine_setup import parse_date
from mytrading.backtest.engine_trading import _initial_stop_price, get_price_with_slippage
from mytrading.backtest.exit_rules import check_should_sell
from mytrading.backtest.models import BacktestConfig, Position
from mytrading.backtest.signal_cache import normalize_input_dates
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.portfolio.lot_size import resolve_sell_shares

try:
    from stable_lady_signal_report import write_outputs
    from stable_lady_stop_variants import VARIANTS, StopVariantStrategy
except ModuleNotFoundError:
    from scripts.research.stable_lady_signal_report import write_outputs
    from scripts.research.stable_lady_stop_variants import VARIANTS, StopVariantStrategy


DEFAULT_WINDOWS = (
    "2024H1:2024-01-01:2024-06-30",
    "2024H2:2024-07-01:2024-12-31",
    "2025H1:2025-01-01:2025-06-30",
    "2025H2:2025-07-01:2025-12-31",
    "2026YTD:2026-01-01:2026-05-08",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate all stable lady stop-loss signals.")
    parser.add_argument("--window", action="append", default=[], help="label:start:end")
    parser.add_argument("--output", default="artifacts/backtest/stable_lady_stop_signal_validation")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--limit", type=int, default=0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(load_kline_data(
        MarketDataPaths(Path(args.data_root)),
        adjust="qfq",
        limit=(args.limit or None),
    ))
    params = load_strategies_config().get("bbi_kdj", {}).get("params", {})
    windows = [_parse_window(raw) for raw in (args.window or DEFAULT_WINDOWS)]
    cases, trades, coverage = [], [], []
    for label, start, end in windows:
        window_cases, window_trades, window_coverage = _run_window(label, start, end, data, params)
        cases.extend(window_cases)
        trades.extend(window_trades)
        coverage.append(window_coverage)
    write_outputs(out_dir, cases, trades, coverage)
    return 0


def _run_window(label: str, start: date, end: date, data: dict, params: dict) -> tuple[list, list, dict]:
    strategy = StopVariantStrategy("tick_close", **params)
    days = _trading_days(data, start, end)
    signal_table = strategy.precompute_signals(data, days) or {}
    signals = [(code, day) for code, dates in signal_table.items() for day in dates]
    executable = [_execution_plan(data[code], code, day) for code, day in signals if code in data]
    executable = [item for item in executable if item is not None]
    cases, trades = [], []
    print(f"{label}: signals={len(signals)} executable={len(executable)}", flush=True)
    for variant in VARIANTS:
        variant_strategy = StopVariantStrategy(variant, **params)
        for plan in executable:
            case, case_trades = _simulate_case(label, variant_strategy, data[plan["code"]], plan)
            cases.append(case)
            trades.extend(case_trades)
        print(f"  {variant}: cases={len(executable)}", flush=True)
    return cases, trades, {
        "window": label,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "signals": len(signals),
        "executable_signals": len(executable),
        "skipped_no_next_bar": len(signals) - len(executable),
    }


def _simulate_case(label: str, strategy, df: pd.DataFrame, plan: dict) -> tuple[dict, list[dict]]:
    config = BacktestConfig()
    cost = CostCalculator(config.trading_costs)
    signal_hist = df.iloc[: plan["buy_idx"]]
    buy_row = df.iloc[plan["buy_idx"]]
    buy_price = get_price_with_slippage(float(buy_row["open"]), True, config.slippage)
    shares = max(100, int((config.initial_capital * config.position_size) / buy_price / 100) * 100)
    stop_loss = strategy.get_stop_loss() or config.default_stop_loss
    context = strategy.get_entry_context(signal_hist)
    context.update({
        "signal_date": plan["signal_date"].isoformat(),
        "entry_buy_bar_low": float(buy_row["low"]),
        "entry_buy_bar_open": float(buy_row["open"]),
        "_factor_hits": list(strategy.get_factor_hits(signal_hist)),
        "_factor_snapshots": dict(strategy.get_factor_snapshots(signal_hist)),
    })
    stop_price = _initial_stop_price(strategy, signal_hist, context, stop_loss)
    if stop_price is not None:
        context["initial_stop_price"] = stop_price
    pos = Position(plan["code"], plan["buy_date"], buy_price, shares, strategy.name, stop_loss, None, context)
    trades, weighted = [], 0.0
    for idx in range(plan["buy_idx"] + 1, len(df)):
        current_date = pd.Timestamp(df.iloc[idx]["date"]).date()
        decision = check_should_sell(strategy, pos, df.iloc[idx], df.iloc[: idx + 1], current_date, config)
        if not decision.should_exit:
            continue
        sell_idx = idx + 1 if idx + 1 < len(df) else idx
        row = _sell_row(label, strategy.variant, pos, df.iloc[sell_idx], decision, current_date, cost, config)
        trades.append(row)
        weighted += row["return"] * row["shares"] / shares
        pos.shares -= row["shares"]
        if pos.shares <= 0:
            return _case_row(label, strategy.variant, plan, buy_price, stop_price, trades, weighted), trades
    row = _final_row(label, strategy.variant, pos, df.iloc[-1], cost, config)
    trades.append(row)
    weighted += row["return"] * row["shares"] / shares
    return _case_row(label, strategy.variant, plan, buy_price, stop_price, trades, weighted), trades


def _sell_row(label: str, variant: str, pos: Position, bar, decision, decision_date, cost, config) -> dict:
    shares = resolve_sell_shares(pos.shares, decision.sell_ratio)
    shares = max(1, min(shares, pos.shares))
    sell_date = pd.Timestamp(bar["date"]).date()
    sell_price = get_price_with_slippage(float(bar["open"]), False, config.slippage)
    return _trade_row(label, variant, pos, sell_date, sell_price, shares, decision.reason,
                      decision.reason_key, decision.decision_layer, decision_date, cost)


def _final_row(label: str, variant: str, pos: Position, bar, cost, config) -> dict:
    sell_date = pd.Timestamp(bar["date"]).date()
    sell_price = get_price_with_slippage(float(bar["close"]), False, config.slippage)
    return _trade_row(label, variant, pos, sell_date, sell_price, pos.shares,
                      "数据截止清仓", "data_end_liquidation", "time", sell_date, cost)


def _trade_row(label, variant, pos, sell_date, sell_price, shares, reason, key, layer, decision_date, cost) -> dict:
    net_sell = shares * sell_price - cost.calculate_sell_cost(shares * sell_price)
    buy_cost = shares * pos.buy_price + cost.calculate_buy_cost(shares * pos.buy_price)
    return {
        "window": label, "variant": variant, "code": pos.code,
        "signal_date": pos.entry_context["signal_date"], "buy_date": pos.buy_date.isoformat(),
        "buy_price": pos.buy_price, "sell_date": sell_date.isoformat(), "sell_price": sell_price,
        "shares": shares, "return": (net_sell - buy_cost) / buy_cost,
        "holding_days": (sell_date - pos.buy_date).days, "exit_reason": reason,
        "reason_key": key, "decision_layer": layer,
        "sell_decision_date": decision_date.isoformat(),
        "initial_stop_price": pos.entry_context.get("initial_stop_price"),
    }


def _case_row(label, variant, plan, buy_price, stop_price, trades, weighted) -> dict:
    final = trades[-1]
    return {
        "window": label, "variant": variant, "code": plan["code"],
        "signal_date": plan["signal_date"].isoformat(), "buy_date": plan["buy_date"].isoformat(),
        "buy_price": buy_price, "initial_stop_price": stop_price,
        "sell_date": final["sell_date"], "weighted_return": weighted,
        "holding_days": final["holding_days"], "exit_reason": final["exit_reason"],
        "reason_key": final["reason_key"], "trade_slices": len(trades),
    }


def _execution_plan(df: pd.DataFrame, code: str, signal_date: date) -> dict | None:
    future = df[df["date"] > pd.Timestamp(signal_date)]
    if future.empty:
        return None
    buy_idx = int(future.index[0])
    buy_date = pd.Timestamp(df.iloc[buy_idx]["date"]).date()
    return {"code": code, "signal_date": signal_date, "buy_idx": buy_idx, "buy_date": buy_date}


def _trading_days(data: dict[str, pd.DataFrame], start: date, end: date) -> list[date]:
    days = {
        pd.Timestamp(d).date()
        for df in data.values()
        for d in df["date"]
        if start <= pd.Timestamp(d).date() <= end
    }
    return sorted(days)


def _parse_window(raw: str) -> tuple[str, date, date]:
    label, start, end = raw.split(":", 2)
    return label, parse_date(start), parse_date(end)


if __name__ == "__main__":
    raise SystemExit(main())
