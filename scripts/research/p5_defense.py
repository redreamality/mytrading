import numpy as np
import pandas as pd

from mytrading.backtest.price_limit import LIMIT_TOLERANCE, limit_threshold
from p5_metrics import enrich, interval, stats, windows
from p5_orders import COST, pnl
from p5_overnight import write
from p5_setups import DAY, ROOT


def live_bbi(close):
    ns = (3, 6, 12, 24)
    a = sum(1/n for n in ns) / 4
    # For a provisional last price p the BBI equals a*p+b. Solve p=BBI(p).
    b = sum(close.shift().rolling(n-1).sum()/n for n in ns) / 4
    return b/(1-a)


def split_gain(qty, entry, first, last, scale):
    early = qty//200*100
    if early == 0:
        return pnl(qty, entry, last, scale)[1]
    cost = pnl(qty, entry, last, scale)[0]
    proceeds = 0
    for amount in (early * first, (qty-early) * last):
        gross = amount*(1-.001*scale)
        proceeds += gross - scale*COST.calculate_sell_cost(gross)
    return proceeds-cost


def line_exit(r, op, e, line_d, line_e, pressure):
    if r.entry > line_d >= r.d_low:
        return op.sell, "D_touch"
    if not (e.open > 0 and e.volume > 0 and np.isfinite(line_e)):
        return r.sell, "unavailable"
    gap = r.d_close > r.bbi_d and e.open <= line_e
    cross = e.open > line_e >= e.low
    if not (gap or cross):
        return r.sell, "no_cross"
    floor = r.d_close * (1-limit_threshold(r.code)+LIMIT_TOLERANCE)
    price = e.low if pressure else (e.open if gap else np.floor(line_e*100)/100)
    if price <= floor:
        return (op.sell if e.open <= floor else r.sell), "blocked_proxy"
    return price, "E_gap" if gap else "E_touch"


def variants(g, frame):
    by_rule = {r.rule:r for r in g.itertuples()}
    last, op, take = (by_rule[k] for k in ("close", "open", "take3"))
    e = frame.loc[last.planned_exit]
    d = frame.loc[last.date]
    for rule in ("close", "open", "guard", "take3", "touch"):
        yield by_rule[rule]._asdict()
    for name, first in (("half_open", op), ("half_take", take)):
        row = last._asdict()
        if (name == "half_take" and first.clock not in ("target", "gap")) or first.blocked:
            yield dict(row, rule=name, reason="no_early_fill")
            continue
        # Separate sell tickets incur their own minimum commission.
        for k, col, paid in [(1, "net", last.paid), (2, "stress", last.paid2)]:
            gain = split_gain(last.qty, last.entry, first.sell, last.sell, k)
            row[col] = gain/paid
        yield dict(row, rule=name, reason="split" if last.qty >= 200 else "single_lot")
    for stress in (False, True):
        price, why = line_exit(last, op, e, d.line, e.line, stress)
        row = last._asdict()
        for k, col in [(1, "net"), (2, "stress")]:
            buy, gain = pnl(last.qty, last.entry, price, k)
            row[col] = gain/buy
        yield dict(row, rule="live_low" if stress else "live_line", reason=why)


def run(out):
    df = pd.read_csv(out/"panic.csv", dtype={"code":str})
    rows = []
    for code, group in df.groupby("code"):
        f = pd.read_csv(DAY/"qfq"/f"{code}.csv", index_col="date")
        f["line"] = live_bbi(f.close)
        for _, g in group.groupby(["group","date","rank"]):
            rows.extend(variants(g, f.reindex(g[["date","planned_exit"]].iloc[0])))
    labels = "model date planned_exit group rank code qty rule reason net stress day night sell_day".split()
    x = pd.DataFrame(rows)[labels]
    x["blocked"] = np.nan
    x = enrich(x)
    summary = []
    for period, part in windows(x):
        for (group, rule), g in part.groupby(["group", "rule"]):
            row = stats(g)
            del row["blocked"]
            summary.append(dict(period=period, group=group, rule=rule, **row, **interval(g,"net")))
    write(x.drop(columns="blocked"), out/"defense.csv")
    write(pd.DataFrame(summary), out/"defense_summary.csv")


if __name__ == "__main__":
    for suffix in ("", "_external"):
        run(ROOT/("p5_overnight"+suffix))
