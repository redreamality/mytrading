"""P4 同期限实验。索引是市场交易日，不以个股有 K 线的天数计时。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

from mytrading.backtest.costs import CostCalculator
from mytrading.portfolio.lot_size import resolve_sell_shares

COST = CostCalculator()
HORIZON = 20
VARIANTS = (
    "baseline", "s1_full", "s1_half", "s1_half_s2", "bbi", "zxdq",
    "s1_half_s2_bbi", "s1_half_s2_zxdq",
)


class Bar(NamedTuple):
    open: float
    high: float
    low: float
    close: float
    s1: bool = False
    heavy_red: bool = False
    below_bbi: bool = False
    below_zxdq: bool = False


@dataclass
class Watch:
    day: int = -1
    high: float = 0
    rebound: bool = False
    cancelled: bool = False

    def observe(self, day: int, bar: Bar, prior: Bar) -> str:
        if self.day == -1:
            if bar.s1:
                self.day, self.high = day, bar.high
                return "s1"
            return ""
        if day - self.day > 10 or bar.high >= self.high * .99:
            self.cancelled = True
        if self.cancelled:
            return ""
        if self.rebound and bar.heavy_red:
            return "s2"
        if bar.close > prior.close or bar.high > prior.high:
            self.rebound = True
        return ""


class Outcome(NamedTuple):
    net_return: float | None
    double_return: float | None
    reason: str
    exit_age: int
    blocked: int
    unavailable: int
    s1_age: int
    trim_age: int
    decision_age: int
    shares_left: int


def simulate(bars: list[Bar | None], start: int, last: int, limit: float,
             qty: int, variant: str, horizon: int = HORIZON) -> Outcome:
    if variant not in VARIANTS:
        raise ValueError(variant)
    prior = bars[start]
    if prior is None:
        raise ValueError("Missing entry")
    stop_price = prior.low - .05
    watch = Watch()
    exit_age = trim_age = decision_age = -1
    blocked = unavailable = 0
    remaining = qty
    gross = gross_double = 0.
    pending = ""
    line = variant.split("_")[-1]
    for day in range(start, last + 1):
        age = day - start
        bar = bars[day]
        if age == horizon and pending in {"", "s1_half"}:
            pending, decision_age = "cap", age - 1
        if bar is None:
            unavailable += int(bool(pending))
            continue
        if pending:
            if bar.open / prior.close - 1 <= -limit:
                blocked += 1
            else:
                sold = resolve_sell_shares(remaining, .5 if pending == "s1_half" else 1.)
                gross += sell_proceeds(sold, bar.open, 1)
                gross_double += sell_proceeds(sold, bar.open, 2)
                remaining -= sold
                if pending == "s1_half":
                    trim_age = age
                if not remaining:
                    exit_age = age
                    break
                pending = ""
        if pending in {"", "s1_half"}:
            signal = watch.observe(age, bar, prior)
            below = (line == "bbi" and bar.below_bbi and prior.below_bbi
                     or line == "zxdq" and bar.below_zxdq and prior.below_zxdq)
            if bar.low < stop_price:
                pending, decision_age = "stop", age
            elif age and below:
                pending, decision_age = line, age
            elif signal == "s2" and "s2" in variant:
                pending, decision_age = "s2", age
            elif signal == "s1" and variant.startswith("s1"):
                pending = "s1_full" if variant == "s1_full" else "s1_half"
                decision_age = age
        prior = bar
    net = stressed = None
    if not remaining:
        net = gross / buy_cost(qty, bars[start].open, 1) - 1
        stressed = gross_double / buy_cost(qty, bars[start].open, 2) - 1
    return Outcome(net, stressed, pending, exit_age, blocked, unavailable,
                   watch.day, trim_age, decision_age, remaining)


def sell_proceeds(qty: int, price: float, multiplier: int) -> float:
    amount = qty * price * (1 - .001 * multiplier)
    return amount - multiplier * COST.calculate_sell_cost(amount)


def buy_cost(qty: int, price: float, multiplier: int) -> float:
    amount = qty * price * (1 + .001 * multiplier)
    return amount + multiplier * COST.calculate_buy_cost(amount)
