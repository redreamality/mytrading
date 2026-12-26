import numpy as np
import pandas as pd

from p5_orders import pnl
from p5_overnight import write
from p5_setups import DAY
from p6_etf import evaluate
from p6_portfolio import account, histories
from p6_regime import OUT


def exit_paths(rows):
    for code, subset in rows.groupby("code"):
        bars = pd.read_csv(DAY/"qfq"/f"{code}.csv", index_col="date")
        for r in subset.itertuples():
            quote = bars.loc[r.planned_exit] if r.planned_exit in bars.index else None
            reason = "scheduled"
            ideal = adverse = r.sell
            if r.turn:
                reason = "turn"
            elif r.reason == "touch":
                reason = "touch_D"
            elif r.blocked:
                reason = "blocked"
            elif quote is not None and quote.open > r.bbi_d >= quote.low:
                reason = "touch_E"
                ideal, adverse = np.floor(r.bbi_d*100)/100, quote.low
            elif quote is not None and r.d_close > r.bbi_d >= quote.open:
                reason = "gap"
                ideal = adverse = quote.open
            yield dict(date=r.date, code=code, reason=reason, rule_net=r.net, actual_proxy=r.sell,
                       net=pnl(r.qty,r.entry,ideal,1)[1]/r.paid,
                       stress=pnl(r.qty,r.entry,adverse,1)[1]/r.paid, white=r.bbi_d)


def rounds(rows):
    daily = rows.groupby("date")[["paid","pnl","paid2","pnl2"]].sum()
    return pd.DataFrame(dict(net=daily.pnl/daily.paid, stress=daily.pnl2/daily.paid2)).reset_index()


def summarize(bought, level):
    for period, g in [("all", bought), ("dev", bought[bought.date<"2025"]),
                      ("review", bought[bought.date>="2025"])]:
        for tag, selected in [("all",g), *g.groupby("regime")]:
            x = rounds(selected)
            if x.empty:
                continue
            m = x.net.idxmax()
            yield dict(level=level, period=period, side=tag, **evaluate(x),
                       omit_best_day=x.net.drop(m).mean(), single_win=(selected.net>0).mean(),
                       single_payoff=-selected.net[selected.net>0].mean()/selected.net[selected.net<0].mean(),
                       single_mean=selected.net.mean(), fills=len(selected))


def main():
    days = pd.Index(pd.read_csv(OUT/"breadth.csv").date)
    data = pd.concat(pd.read_csv(OUT/f"orders_{k}.csv", dtype={"code":str}) for k in ("dev","review"))
    f = data.query("model=='liquid' and group=='signal' and rule in ['defend','rejected']")
    marks = histories(f, DAY/"qfq", days)
    rows = []
    for level in (.80,.85,.90):
        ledger, _, _ = account(f[f.down>=level], marks, "signal", "defend", 1)
        bought = ledger[ledger.result=="bought"]
        rows.extend(summarize(bought, level))
        if level == .85:
            white = pd.DataFrame(exit_paths(bought))
            write(white, OUT/"white.csv")
            print(white.groupby("reason")[["rule_net","net","stress"]].agg(["size","mean"]).round(4))
    summary = pd.DataFrame(rows)
    write(summary, OUT/"stability.csv")
    columns = "level period side n win payoff net stress omit_best_day single_win single_payoff fills".split()
    print(summary[summary.side.eq("all") | summary.level.eq(.85)][columns].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
