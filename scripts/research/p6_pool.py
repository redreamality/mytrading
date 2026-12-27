import argparse

import numpy as np
import pandas as pd

from mytrading.backtest.price_limit import limit_threshold
from p5_overnight import PREFIXES, write
from p5_setups import DAY
from p6_regime import AMV, OUT, visible


def quotes(codes, dates, kind="qfq"):
    cols = ["open", "high", "low", "close", "volume"]
    prices = np.empty((len(dates), len(codes), 5))
    for i, code in enumerate(codes):
        f = pd.read_csv(DAY/kind/f"{code}.csv", index_col="date", usecols=["date", *cols])
        prices[:, i] = f[cols].reindex(dates).to_numpy()
        if (i+1) % 1000 == 0:
            print(i+1, "stocks", flush=True)
    return prices


def factors(q, dates, codes):
    o, h, low, c, v = [pd.DataFrame(x, index=dates, columns=codes) for x in np.moveaxis(q, 2, 0)]
    liquid = (c*v*100).rolling(20).median()
    ret = c.pct_change(fill_method=None)
    sigma = ret.rolling(20).std()
    valid = (v > 0) & (low > 0) & (low <= c) & (c <= h) & (low <= o) & (o <= h)
    ok = (valid.rolling(21).sum() == 21) & (liquid >= 5e7) & (c >= 3) & (sigma > 0)
    ok &= c.notna().cumsum() > 120
    return dict(close=c, ret=ret, liquid=liquid, sigma=sigma, valid=ok,
                prior=sigma.shift(), strength=c.shift()/c.shift(21)-1,
                reclaim=((c-low)/(h-low).replace(0, np.nan)).fillna(0))


def limits(day, codes):
    return np.array([.1 if day < "2020-08-24" and code.startswith("30") else limit_threshold(code)
                     for code in codes])


def choices(values, lim):
    c, ret = values["close"], values["ret"]
    liquid, vol, prior = values["liquid"], values["sigma"], values["prior"]
    cap = np.floor(c*104+1e-8)/100
    budget = values["valid"] & (cap*100*1.004 <= 20000)
    hit = (ret <= -.05) & (ret > -lim+.005)
    scores = dict(liquid=liquid, calm=-vol, surprise=-ret/np.where(prior > 0, prior, np.nan),
                  reclaim=values["reclaim"], strength=values["strength"])
    for name, score in scores.items():
        idx = np.flatnonzero(hit & budget & np.isfinite(score))
        picks = idx[np.argsort(-score[idx], kind="stable")[:2]]
        used = set()
        for rank, i in enumerate(picks, 1):
            yield name, rank, "signal", i
            other = np.flatnonzero(budget & ~hit & (lim == lim[i]))
            dist = abs(np.log(liquid[other]/liquid[i])) + abs(np.log(vol[other]/vol[i]))
            j = next((j for j in other[dist.argsort()] if j not in used), None)
            if j is not None:
                used.add(j)
                yield name, rank, "control", j


def scan(codes, dates, source):
    x = factors(quotes(codes, dates), dates, codes)
    market = visible(dates, source)
    market["eligible"] = x["valid"].sum(axis=1)
    market["down"] = ((x["ret"] < 0) & x["valid"]).sum(axis=1) / market.eligible.clip(lower=1)
    market["seen"] = x["close"].notna().sum(axis=1)
    rows = []
    for day, row in market.loc["2020":].iterrows():
        if row.down < .75 or row.regime not in ("bull", "bear"):
            continue
        values = {k: f.loc[day].to_numpy() for k, f in x.items()}
        for name, rank, group, i in choices(values, limits(day, codes)):
            rows.append(dict(signal_date=day, code=codes[i], model=name, rank=rank, group=group,
                             down=row.down, regime=row.regime, asof=row.date,
                             ref=values["close"][i], change=values["ret"][i]))
    return pd.DataFrame(rows), market.add_prefix("visible_").reset_index()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--limit", type=int)
    n = cli.parse_args().limit
    dest = OUT/f"pilot{n}" if n else OUT
    dest.mkdir(parents=True, exist_ok=True)
    codes = sorted(p.stem for p in (DAY/"qfq").glob("*.csv") if p.stem.startswith(PREFIXES))[:n]
    dates = pd.Index(pd.read_csv("data/index/sh000001.csv").date)
    picks, daily = scan(codes, dates, pd.read_csv(AMV))
    print(len(codes), "stocks", len(picks), "orders")
    write(picks, dest/"pool.csv")
    write(daily, dest/"breadth.csv")
