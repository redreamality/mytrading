from dataclasses import dataclass
from math import isfinite

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.engine_trading import get_price_with_slippage
from mytrading.backtest.price_limit import LIMIT_TOLERANCE, limit_threshold

COST = CostCalculator()
CAPITAL = 100_000


@dataclass
class Holding:
    shares: int
    paid: float
    mark: float
    entered: int
    stop: float
    reason: str = ""


def fill_price(code, quote, buy, scale):
    opening, volume, previous, close, low = quote
    if not all(isfinite(x) and x > 0 for x in (opening, volume, previous)):
        return None
    change = (opening / previous - 1) * (1 if buy else -1)
    if change >= limit_threshold(code) - LIMIT_TOLERANCE:
        return None
    return get_price_with_slippage(opening, buy, .001 * scale)


def buy_order(price, budget, stop, risk, scale):
    if risk and not 0 < stop < price:
        return 0, 0
    lots = int(budget / (price * 100))
    if risk:
        lots = min(lots, int(risk / ((price - stop) * 100)))
    while lots > 0:
        qty = lots * 100
        paid = price * qty + scale * COST.calculate_buy_cost(price * qty)
        if paid <= budget:
            if not risk:
                return qty, paid
            exit_value = get_price_with_slippage(stop, False, .001 * scale) * qty
            if paid - exit_value + scale * COST.calculate_sell_cost(exit_value) <= risk:
                return qty, paid
        lots -= 1
    return 0, 0


def settle_open(held, orders, bars, t, cash, scale, counts):
    for code, pos in list(held.items()):
        if not pos.reason:
            continue
        price = fill_price(code, bars[code][t], False, scale)
        if price is None:
            counts["sell_blocked"] += 1
            continue
        assert t > pos.entered
        amount = price * pos.shares
        proceeds = amount - scale * COST.calculate_sell_cost(amount)
        cash += proceeds
        counts["realized"] += proceeds - pos.paid
        counts["sold_" + pos.reason] += 1
        del held[code]
    for code, budget, stop, risk in orders:
        counts["orders"] += 1
        price = fill_price(code, bars[code][t], True, scale)
        if price is None or len(held) >= 5:
            counts["open_blocked"] += 1
            continue
        if risk is not None and not 0 < stop < price:
            counts["invalid_stop"] += 1
            continue
        qty, paid = buy_order(price, min(cash, budget), stop, risk, scale)
        if not qty:
            counts["budget_rejected"] += 1
            continue
        assert code not in held
        held[code] = Holding(qty, paid, price, t, stop)
        cash -= paid
        counts["bought"] += 1
    assert cash >= 0 and len(held) <= 5
    return cash


def simulate(days, bars, picks, bear, mode, scale=1):
    from collections import Counter

    cash, held, orders, counts = CAPITAL, {}, [], Counter()
    nav, exposure, peak, underwater, longest = [], [], CAPITAL, 0, 0
    for t in days:
        cash = settle_open(held, orders, bars, t, cash, scale, counts)
        cautious = bear[t]
        stale_value = 0
        for code, pos in held.items():
            close = bars[code][t][3]
            if close > 0 and isfinite(close):
                pos.mark = close
            else:
                counts["stale_marks"] += 1
                stale_value += pos.shares * pos.mark
            if pos.reason:
                continue
            if mode == "flatten" and cautious:
                pos.reason = "market"
            elif mode not in ("ten_only", "pause_ten") and 0 < close <= pos.stop:
                pos.reason = "stop"
            elif t - pos.entered >= 9:
                pos.reason = "time"
        invested = sum(p.shares * p.mark for p in held.values())
        equity = invested + cash
        assert abs(equity - CAPITAL - counts["realized"] - invested + sum(p.paid for p in held.values())) < .001
        nav.append(equity)
        exposure.append(invested / equity)
        peak = max(peak, equity)
        underwater = underwater + 1 if equity < peak else 0
        longest = max(underwater, longest)
        counts["drawdown"] = max(counts["drawdown"], 1 - equity / peak)
        orders = []
        if cautious and mode in ("pause", "flatten", "pause_ten"):
            continue
        slots = 5 - sum(not pos.reason for pos in held.values())
        weight = .1 if mode == "half" or (mode == "bear_half" and cautious) else .2
        budget = weight * (CAPITAL if mode == "principal" else equity)
        for code in picks.get(t, []):
            if len(orders) >= slots:
                break
            if code not in held:
                risk = {"risk": equity * .005, "filter": 0}.get(mode)
                orders.append((code, budget, bars[code][t][4] - .05, risk))
    assert counts["orders"] == sum(counts[k] for k in ("bought", "open_blocked", "budget_rejected", "invalid_stop"))
    fields = ("orders", "bought", "budget_rejected", "invalid_stop", "open_blocked", "sell_blocked",
              "stale_marks", "sold_stop", "sold_market", "sold_time", "drawdown")
    metrics = {key: counts[key] for key in fields}
    return dict(metrics, ret=equity / CAPITAL - 1, underwater=longest, exposure=sum(exposure) / len(days),
                end_value=invested, stale_value=stale_value, unclosed=len(held), flat_days=exposure.count(0)), nav, exposure
