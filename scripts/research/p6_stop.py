import numpy as np
import pandas as pd

from p5_orders import pnl
from p5_overnight import write
from p5_setups import DAY
from p6_etf import evaluate
from p6_payoff import tails
from p6_regime import OUT
from p6_stability import rounds


def stop_price(entry, quote, default, distance, penalty):
    stop = np.floor(entry*(1-distance)*100+1e-8)/100
    if quote.open <= stop:
        return quote.open, "gap"
    if quote.low <= stop:
        return max(quote.low, stop*(1-penalty)), "cross"
    return default, "expire"


def run(f, quotes, distance, penalty):
    records = []
    for r in f.itertuples():
        if r.blocked or r.clock=="open":
            price, trigger = r.sell, "prior"
        else:
            price, trigger = stop_price(r.entry, quotes[r.code].loc[r.exit_date], r.sell, distance, penalty)
        paid, gain = pnl(r.qty, r.entry, price, 1)
        paid2, gain2 = pnl(r.qty, r.entry, price, 2)
        records.append(dict(date=r.date, code=r.code, price=price, paid=paid, pnl=gain, paid2=paid2,
                            pnl2=gain2, trigger=trigger, distance=distance, penalty=penalty))
    return pd.DataFrame(records)


if __name__ == "__main__":
    ledger = pd.read_csv(OUT/"ledger.csv", dtype={"code":str})
    f = ledger.query("group=='signal' and rule=='defend' and scale==1 and result=='bought'")
    quotes = {c:pd.read_csv(DAY/"qfq"/f"{c}.csv", index_col="date") for c in f.code.unique()}
    trades, rows = [], []
    for d in (.01,.02,.03):
        for penalty in (0,.005):
            cases = run(f,quotes,d,penalty)
            trades.append(cases)
            g = rounds(cases)
            for label, x in (("dev",g[g.date<"2025"]), ("review",g[g.date>="2025"]), ("all",g)):
                rows.append(dict(period=label, distance=d, penalty=penalty, **evaluate(x), **tails(x)))
    result = pd.DataFrame(rows)
    write(result, OUT/"stop_summary.csv")
    write(pd.concat(trades), OUT/"stop_trades.csv")
    print(result["period distance penalty win payoff net stress losing_streak without_top3".split()]
          .round(4).to_string(index=False))
