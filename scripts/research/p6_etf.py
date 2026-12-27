import numpy as np
import pandas as pd

from mytrading.indicators import compute_bbi
from p5_metrics import interval
from p5_orders import exit_order
from p5_overnight import write
from p6_etf_bars import ETF, FUNDS
from p6_regime import OUT


def fees(amount, scale):
    return scale * (np.maximum(5., amount*.00025) + amount*.0005)


def fund(code, market):
    q = pd.read_csv(ETF/f"{code}.csv", index_col="date").reindex(market.index)
    split = {"510500": "2022-08-29", "512100": "2022-09-05"}.get(code)
    out = market[["visible_down", "visible_regime"]].copy()
    out["code"], out["signal"] = code, out.index
    out["date"] = out.signal.shift(-1)
    out["end"] = out.signal.shift(-2)
    cap = np.floor(q.close*1040+1e-8)/1000
    out["qty"] = np.floor(20000/(cap*1.004)/100)*100
    out["entry"] = q.open.shift(-1)
    out["cap"] = cap
    ready = (out.date.str[:4] == out.end.str[:4]) & (out.signal >= "2020") & (q.volume > 0)
    if split:
        # Avoid treating a discontinuity in unit prices as a holding return.
        start = "2022-09-02" if code == "512100" else split
        ready &= ~((out.signal < split) & (out.end >= start))
    ready &= (out.entry*1.001 < cap) & (q.volume.shift(-1) > 0)
    touch = (out.entry > compute_bbi(q)) & (q.low.shift(-1) <= compute_bbi(q))
    turn = market.visible_turn.shift(-1).eq(True)
    for rule, early in [("close", False), ("turn", turn), ("defend", turn | touch), ("open", True)]:
        x = out.assign(rule=rule, sell=np.where(early, q.open.shift(-2), q.close.shift(-2)))
        x = x[ready].copy()
        x["planned"] = x.end
        bars = q["open high low close volume".split()].to_numpy()
        for day in x.index[~(x.sell > q.close.shift(-1)[ready]*.905)]:
            d = q.index.get_loc(day)+1
            i, price, _ = exit_order(bars, d, len(q), .095, "close")
            x.loc[day, ["end", "sell"]] = [q.index[i], price]
        for scale, key in [(1,"net"), (2,"stress")]:
            buy = x.entry*x.qty
            sell = x.sell*x.qty
            x[key] = (sell-fees(sell, scale))/(buy+fees(buy, scale))-1
        yield x


def evaluate(g):
    w = g.net
    return dict(n=len(w), win=(w>0).mean(), payoff=-w[w>0].mean()/w[w<0].mean(),
                net=w.mean(), stress=g.stress.mean(), **interval(g.reset_index(drop=True), "net"))


if __name__ == "__main__":
    calendar = pd.read_csv(OUT/"breadth.csv", index_col="date")
    trials = pd.concat([x for code in FUNDS for x in fund(code, calendar)], ignore_index=True)
    basket = trials.groupby(["date", "signal", "rule", "visible_down", "visible_regime"], as_index=False)
    panel = basket[["net","stress"]].mean().assign(code="basket")
    rows = []
    for (code, rule), g in pd.concat([trials, panel], ignore_index=True).groupby(["code","rule"]):
        for label, p in [("dev", g[g.signal<"2025"]), ("review", g[g.signal>="2025"]), ("all", g)]:
            for gate, mask in [("shock", p.visible_down >= .85), ("normal", p.visible_down < .85)]:
                rows.append(dict(code=code, rule=rule, period=label, gate=gate, **evaluate(p[mask])))
    summary = pd.DataFrame(rows)
    write(summary, OUT/"etf_comparison.csv")
    write(trials, OUT/"etf_trades.csv")
    print(summary.query("gate == 'shock' and rule == 'defend'").round(4).to_string(index=False))
