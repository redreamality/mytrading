import numpy as np
import pandas as pd

from p5_overnight import write
from p5_setups import ROOT


def windows(frame):
    d = frame.date
    yield "all", frame
    yield "dev", frame[d < "2025"]
    yield "review", frame[d >= "2025"]
    yield "early26", frame[(d >= "2026") & (frame.planned_exit <= "2026-05-18")]
    yield "late26", frame[d > "2026-05-18"]
    yield from frame.groupby(d.str[:4])


def interval(g, col):
    x = g[col].dropna()
    if x.empty:
        return {}
    monthly = x.groupby(g.loc[x.index, "date"].str[:7]).agg(["sum", "count"])
    sums, counts = monthly.to_numpy().T
    if len(sums) < 2:
        return {col+"_months": len(sums)}
    b = np.random.default_rng(126).integers(0, len(sums), size=(3000, len(sums)))
    low, high = np.quantile(sums[b].sum(1)/counts[b].sum(1), [.025, .975])
    k = sums.argmax()
    return {col+"_months": len(sums), col+"_low": low, col+"_high": high,
            col+"_omit_best": (sums.sum()-sums[k])/(counts.sum()-counts[k])}


def stats(g):
    x = g.net.dropna()
    win, loss = x[x > 0].mean(), -x[x < 0].mean()
    out = dict(filled=len(g), closed=len(x), dates=g.date.nunique(), win=(x > 0).mean(),
               payoff=win/loss, mean_win=win, mean_loss=loss, net=x.mean(),
               es05=x.nsmallest(max(1, int(np.ceil(.05*len(x))))).mean(),
               stress=g.stress.mean(), blocked=(g.blocked > 0).sum(),
               day=g.day.mean(), night=g.night.mean(), sell_day=g.sell_day.mean(),
               paired=g.edge.count(), edge=g.edge.mean(), vs_close=g.increment.mean())
    return out


def enrich(f):
    keys = ["model", "date", "rank"]
    f = f.merge(f.loc[f.rule=="close", keys+["group", "net"]].rename(columns={"net": "base"}),
                on=keys+["group"], validate="m:1")
    peers = f.loc[f.group=="control", keys+["rule", "net"]].rename(columns={"net": "peer"})
    f = f.merge(peers, on=keys+["rule"], how="left", validate="m:1")
    f["increment"] = f.net - f.base
    f["edge"] = (f.net - f.peer).where(f.group == "signal")
    return f


def analyze(out):
    f = enrich(pd.read_csv(out/"trades.csv.gz", dtype={"code": str}))
    orders = pd.read_csv(out/"orders.csv", dtype={"code": str})
    summary, rejected = [], []
    for label, chunk in windows(orders):
        rejected.append(chunk.groupby(["model", "group", "status"]).size()
                        .rename("plans").reset_index().assign(period=label))
    for label, chunk in windows(f):
        for (model, group, rule), g in chunk.groupby(["model", "group", "rule"]):
            row = dict(period=label, model=model, group=group, rule=rule, **stats(g))
            if model == "panic" or rule in ("guard", "close"):
                for col in ("net", "edge", "increment"):
                    row.update(interval(g, col))
            summary.append(row)
    write(pd.DataFrame(summary), out/"metrics.csv")
    write(pd.concat(rejected), out/"status.csv")
    write(f.loc[f.model=="panic"], out/"panic.csv")
    white(f, out)


def white(f, out):
    g = f[f.group=="signal"].drop_duplicates(["code", "date", "rule"]).copy()
    touched = (g.entry > g.bbi_t) & (g.d_low <= g.bbi_t)
    g["state"] = np.select([touched & (g.d_close > g.bbi_d), touched, g.d_close <= g.bbi_d],
                           ["recovered", "failed", "below_other"], default="above_other")
    g["position"] = np.where(g.d_close > g.entry, "up", "flat_or_down")
    parts = []
    for label, chunk in windows(g):
        x = chunk.groupby(["state", "position", "rule"]).agg(
            n=("net", "count"), mean=("net", "mean"), vs_close=("increment", "mean"),
            q05=("net", lambda s: s.quantile(.05)), changed=("increment", lambda s: (s.abs()>0).sum()))
        parts.append(x.reset_index().assign(period=label))
    write(pd.concat(parts), out/"white_states.csv")


if __name__ == "__main__":
    for suffix in ("", "_external"):
        analyze(ROOT/("p5_overnight"+suffix))
