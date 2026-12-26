import numpy as np

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.price_limit import LIMIT_TOLERANCE, limit_threshold

COST = CostCalculator()
RULES = ("open", "close", "break_low", "touch", "below", "zx", "time", "giveback", "s1",
         "guard", "guard_touch", "guard_no_line", "guard_no_s1", "take3")


def decisions(t, d):
    op, high, low, close, _, bbi, zx, s1 = d[:8]
    flags = dict(break_low=close < t[2], touch=op > t[5] >= low, below=close <= bbi,
                 zx=close <= zx, time=close <= op,
                 giveback=high >= op * 1.03 and close <= high * .97, s1=bool(s1))
    base = ["break_low", "giveback", "s1", "time"]
    choices = {"guard": ["below", *base], "guard_touch": ["touch", *base],
               "guard_no_line": base, "guard_no_s1": ["below", "break_low", "giveback", "time"]}
    modes = dict(open="open", close="close", take3="take3")
    modes.update({key: key if flag else "close" for key, flag in flags.items()})
    for k, keys in choices.items():
        modes[k] = next((key for key in keys if flags[key]), "close")
    return modes, "".join(k + "|" for k, v in flags.items() if v)


def exit_order(f, d, end, limit, mode):
    prev = f[d, 3]
    for i in range(d + 1, end):
        op, high, _, close, volume = f[i, :5]
        if not (op > 0 and volume > 0):
            continue
        floor = prev * (1 - limit)
        if i == d + 1 and mode in ("close", "take3"):
            target = np.ceil(f[d, 0] * 103 - 1e-8) / 100
            if mode == "take3" and op > target and op > floor:
                return i, op, "gap"
            if mode == "take3" and high > target + .01 and target > floor:
                return i, target, "target"
            price, clock = close, "close"
        else:
            price, clock = op, "open"
        if price > floor:
            return i, price, clock
        if close > 0:
            prev = close
    return end, np.nan, "pending"


def pnl(qty, op, sell, scale):
    buy = op * qty * (1 + scale * .001)
    sell = sell * qty * (1 - scale * .001)
    paid = buy + scale * COST.calculate_buy_cost(buy)
    received = sell - scale * COST.calculate_sell_cost(sell)
    return paid, received - paid


def quote_size(close, discount=False):
    cap = np.floor(close * (98 if discount else 104) + 1e-8) / 100
    return cap, int(20000 / (cap * 1.004) / 100) * 100


def replay(code, f, dates, t, end, discount, *, daily_limit=None):
    limit = (daily_limit if daily_limit is not None else limit_threshold(code)) - LIMIT_TOLERANCE
    d = t + 1
    if d + 1 >= min(end, len(f), len(dates)):
        return "incomplete", []
    op = f[d, 0]
    cap, qty = quote_size(f[t, 3], discount)
    if not (op > 0 and f[d, 4] > 0):
        return "unavailable", []
    if op * 1.002 >= cap:
        return "unfilled_limit", []
    if not qty:
        return "lot", []
    if not (f[d, 3] > 0):
        raise ValueError(f"missing close: {code} {dates[d]}")
    modes, flags = decisions(f[t], f[d])
    rows = []
    cache = {}
    for rule, reason in modes.items():
        mode = reason if reason in ("close", "take3") else "open"
        if mode not in cache:
            i, price, clock = exit_order(f, d, end, limit, mode)
            paid, gain = pnl(qty, op, price, 1)
            paid2, gain2 = pnl(qty, op, price, 2)
            cache[mode] = dict(exit_date=dates[i] if i < end else "", clock=clock,
                               blocked=i-d-1, net=gain/paid, stress=gain2/paid2,
                               paid=paid, pnl=gain, paid2=paid2, pnl2=gain2,
                               day=f[d, 3]/op-1, night=f[d+1, 0]/f[d, 3]-1,
                               sell_day=f[d+1, 3]/f[d+1, 0]-1 if f[d+1, 0] > 0 else np.nan,
                               qty=qty, trigger=flags, entry=op, sell=price, bbi_t=f[t,5],
                               bbi_d=f[d,5], d_close=f[d,3], d_low=f[d,2], cap=cap)
        rows.append(dict(rule=rule, reason=reason, **cache[mode]))
    return "bought", rows
