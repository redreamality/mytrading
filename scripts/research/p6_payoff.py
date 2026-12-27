import pandas as pd

from p5_overnight import write
from p5_setups import DAY
from p6_etf import evaluate
from p6_portfolio import account, histories
from p6_regime import OUT
from p6_stability import rounds


def tails(g):
    x = g.sort_values("date").net
    streak = (~x.gt(0)).groupby(x.gt(0).cumsum()).sum()
    avg_win, avg_loss = x[x>0].mean(), -x[x<0].mean()
    return dict(avg_win=avg_win, avg_loss=avg_loss, breakeven=avg_loss/(avg_loss+avg_win),
                losing_streak=int(streak.max()), worst=x.min(), best=x.max(),
                without_top3=x.sort_values().iloc[:-3].mean())


def variants(g):
    yield "close", g[g.rule.isin(["close","rejected"])]
    yield "defend", g[g.rule.isin(["defend","rejected"])]
    loss = g.day.le(0)
    failed = g.trigger.str.contains("break_low", na=False)
    defense = g.turn.eq(True) | g.trigger.str.contains("touch", na=False)
    for key, flags in (("loss",loss),("failed",failed),("both",loss & failed)):
        for guard in (False, True):
            early = flags | (defense if guard else False)
            yield key+("_defense" if guard else ""), g[g.rule.eq("rejected") |
                   (g.rule.eq("open") & early) | (g.rule.eq("close") & ~early)]


def compare(data, marks):
    for name in ("liquid","strength","surprise"):
        pool = data[data.model.eq(name)]
        for gate in (("all","bear") if name=="liquid" else ("bear",)):
            group = pool if gate=="all" else pool[pool.regime.eq("bear")]
            for rule, selected in variants(group):
                ledger, _, _ = account(selected,marks,"signal",rule,1)
                r = rounds(ledger[ledger.result.eq("bought")])
                for label, part in (("dev",r[r.date<"2025"]),("review",r[r.date>="2025"]),("all",r)):
                    yield dict(model=name, gate=gate, rule=rule, period=label, **evaluate(part), **tails(part))


def main():
    days = pd.Index(pd.read_csv(OUT/"breadth.csv").date)
    data = pd.concat([pd.read_csv(OUT/f"orders_{stage}.csv", dtype={"code":str})
                      for stage in ("dev","review")], ignore_index=True)
    data = data[data.group.eq("signal") & data.down.ge(.85)
                & data.model.isin(["liquid","strength","surprise"])]
    marks = histories(data, DAY/"qfq", days)
    result = pd.DataFrame(compare(data,marks))
    write(result, OUT/"payoff.csv")
    dev = result[result.period.eq("dev")].copy()
    dev["ok"] = (dev.n>=30) & (dev.payoff>=1.5) & (dev.stress>0) & (dev.net_omit_best>0)
    print(dev.sort_values(["ok","net_omit_best"],ascending=False).head(5).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
