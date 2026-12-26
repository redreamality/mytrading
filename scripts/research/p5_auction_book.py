from __future__ import annotations

import numpy as np

from mytrading.backtest.costs import CostCalculator, TradingCosts
from p5_auction_inputs import LIMITS

NORMAL = CostCalculator()
EARLY = CostCalculator(TradingCosts(stamp_tax_rate=.001))
INITIAL = 100_000.


def debit(price, qty, scale):
    amount = qty * price
    return amount + scale * (NORMAL.calculate_buy_cost(amount) + .001 * amount)


def credit(price, qty, day, scale):
    cost = EARLY if day < "2023-08-28" else NORMAL
    amount = qty * price
    return amount - scale * (cost.calculate_sell_cost(amount) + .001 * amount)


def picks(data, t, model, control):
    rank = data["rank"][t]
    valid = np.isfinite(rank)
    signal = data[model][t]
    n = min(5, (signal & valid).sum())
    pool = np.flatnonzero(valid & (signal != control))
    return pool[np.argsort(-rank[pool], kind="stable")[:n]]


def plan(days, codes, data, t, model, control, cash, positions):
    allowed = cash
    pending = {}
    for j in picks(data, t, model, control):
        if j in positions or len(positions) + len(pending) >= 5:
            continue
        prev = data["close"][t, j]
        limit = (round(prev * 100) * LIMITS[model] // 100) / 100
        qty = int(min(20000., allowed) / limit / 100) * 100
        while qty and debit(limit, qty, 2) > min(20000., allowed):
            qty -= 100
        if not qty:
            continue
        allowed -= debit(limit, qty, 2)
        pending[j] = dict(code=codes[j], signal=days[t], entry=days[t+1], prev=prev, limit=limit,
                          qty=qty, status="submitted", blocked=0, missing=0, floor=False,
                          exit_day="", ret=np.nan, stressed=np.nan)
    assert allowed >= -1e-7
    return pending


def replay(days, codes, data, ix, model, control):
    cash = stressed = INITIAL
    positions, pending = {}, {}
    orders, nav = [], []
    for i in ix:
        day = days[i]
        for j, order in list(positions.items()):
            op = data["open"][i, j]
            close = data["close"][i, j]
            if not np.isfinite(op):
                order["missing"] += 1
            elif op / order["mark"] - 1 <= -.095:
                order["blocked"] += 1
                order["mark"] = close
            else:
                amount = credit(op, order["qty"], day, 1)
                pressure = credit(op, order["qty"], day, 2)
                cash += amount
                stressed += pressure
                order.update(status="closed", exit_day=day, exit_price=op,
                             ret=amount / order["cost"] - 1, stressed=pressure / order["double_cost"] - 1)
                del positions[j]
        for j, order in pending.items():
            price = data["close"][i, j]
            if not np.isfinite(price):
                order["status"] = "unavailable"
            elif price >= order["limit"]:
                order["status"] = "unfilled"
            else:
                cost = debit(price, order["qty"], 1)
                pressure = debit(price, order["qty"], 2)
                cash -= cost
                stressed -= pressure
                order.update(status="held", price=price, mark=price, cost=cost, double_cost=pressure,
                             floor=price / order["prev"] - 1 <= -.095)
                positions[j] = order
        assert min(cash, stressed) >= -1e-7 and len(positions) <= 5
        marks = sum(o["mark"] * o["qty"] for o in positions.values())
        nav.append(dict(day=day, equity=cash + marks, stressed=stressed + marks,
                        cash=cash, holdings=len(positions)))
        pending = {}
        if i + 2 <= ix[-1]:
            pending = plan(days, codes, data, i, model, control, min(cash, stressed), positions)
            orders.extend(pending.values())
    return orders, nav
