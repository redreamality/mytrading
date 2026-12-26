from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.exit_rules import check_should_sell
from mytrading.backtest.models import BacktestConfig, Position
from mytrading.backtest.price_limit import LIMIT_TOLERANCE, is_limit_down, limit_threshold
from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df
from mytrading.portfolio.lot_size import resolve_sell_shares
from mytrading.stoploss import PositionInfo


NAME = "bbi_kdj_line_lifecycle"
PATHS = MarketDataPaths(Path("data"))
SPEC = load_strategies_config()[NAME].copy()
SPEC.pop("red_layer_gate", None)
STRATEGY = create_strategy_from_definition(NAME, SPEC, paths=PATHS)
COST = CostCalculator()
CONFIG = BacktestConfig(holding_days=10000)
START = date(2022, 1, 1)
END = date(2026, 12, 15)
DAYS = sorted(d for d in pd.read_csv(PATHS.index_path(code="sh000001"),
              parse_dates=["date"]).date.dt.date if START <= d <= END)


@lru_cache(maxsize=48)
def load(code):
    frame = standardize_kline_df(pd.read_csv(PATHS.kline_day_dir / "qfq" / f"{code}.csv"))
    return frame, {day: i for i, day in enumerate(frame.date)}


@dataclass
class Book:
    shares: int
    proceeds: float = 0.
    final_age: int = 0
    reason: str = ""
    trims: int = 0

    def fill(self, ratio, price, age, reason):
        if not self.shares:
            return
        quantity = resolve_sell_shares(self.shares, ratio)
        sold = quantity * price * .999
        self.proceeds += sold - COST.calculate_sell_cost(sold)
        self.shares -= quantity
        self.final_age = age
        self.reason = reason
        self.trims += int(ratio < 1)


def run_path(row, disable_runner=False):
    code, signal, bought = row.code, row.signal_date, row.entry_date
    frame, lookup = load(code)
    b = DAYS.index(bought)
    assert DAYS[b-1] == signal
    limit = limit_threshold(code) - LIMIT_TOLERANCE
    entry = frame.iloc[lookup[bought]]
    assert entry.volume > 0 and entry.open / frame.close.iloc[lookup[signal]] - 1 < limit
    buy = entry.open * 1.001
    qty = int(20000 / buy / 100) * 100
    assert qty > 0
    basis = qty * buy + COST.calculate_buy_cost(qty * buy)
    context = STRATEGY.get_entry_context(frame.iloc[:lookup[signal] + 1])
    context.update(signal_date=str(signal), entry_buy_bar_open=entry.open, entry_buy_bar_low=entry.low)
    stop = STRATEGY.get_stop_loss()
    runner = None if disable_runner else STRATEGY.get_profit_runner()
    pos = Position(code, bought, buy, qty, NAME, None, runner, context)
    info = PositionInfo(code=code, buy_date=bought, buy_price=buy, shares=qty, entry_context=context)
    books = {k: Book(qty) for k in ("dynamic", "no_stop", "no_profit_trim", "stop_only")}
    blocked = 0
    for age in range(2, 21):
        current, following = DAYS[b + age - 1], DAYS[b + age]
        if current not in lookup or following not in lookup:
            return dict(path_status="missing_bar")
        hist = frame.iloc[:lookup[current] + 1]
        bar = hist.iloc[-1]
        next_bar = frame.iloc[lookup[following]]
        if not (next_bar.volume > 0 and next_bar.open > 0 and bar.close > 0):
            return dict(path_status="bad_bar")
        locked = next_bar.open / bar.close - 1 <= -limit
        if age in (5, 10, 20) and not locked:
            amount = qty * next_bar.open * .999
            assert np.isclose((amount - COST.calculate_sell_cost(amount)) / basis - 1,
                              getattr(row, f"ret{age}"))
        if age == 20:
            if locked:
                return dict(path_status="blocked_cap")
            for book in books.values():
                book.fill(1., next_bar.open, age, "cap")
            break
        stopped = stop.should_exit(info, bar, hist)[0]
        state_before = pos.entry_context.copy()
        decision = None
        if any(books[k].shares for k in ("dynamic", "no_stop", "no_profit_trim")):
            decision = check_should_sell(STRATEGY, pos, bar, hist, current, CONFIG)
        if locked or is_limit_down(code, hist):
            if decision and decision.should_exit:
                pos.entry_context = state_before
            blocked += int(locked and (stopped or bool(decision and decision.should_exit)))
            continue
        if stopped:
            for key in ("dynamic", "no_profit_trim", "stop_only"):
                books[key].fill(1., next_bar.open, age, "strategy_stop_loss")
        if not decision or not decision.should_exit:
            continue
        for key in ("dynamic", "no_stop", "no_profit_trim"):
            if key == "no_profit_trim" and decision.reason_key == "strategy_trim_signal":
                continue
            books[key].fill(decision.sell_ratio, next_bar.open, age, decision.reason_key)
        pos.shares = books["no_stop"].shares
    assert not any(book.shares for book in books.values())
    return dict(path_status="ok", blocked_opens=blocked, actual_reason=books["dynamic"].reason,
                trims=books["dynamic"].trims, age=books["dynamic"].final_age,
                **{k: v.proceeds / basis - 1 for k, v in books.items()})
