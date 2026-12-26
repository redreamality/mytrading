import argparse

import numpy as np
import pandas as pd

from p5_orders import replay
from p5_overnight import universe, write
from p5_setups import ROOT, load

RULES = ("open", "close", "guard")


def match(data, valid, panic, t):
    pool = np.flatnonzero(valid[:, t])
    liq, vol = data[:, t, -2:].T
    order = pool[np.argsort(-liq[pool], kind="stable")]
    choices = order[panic[order, t]]
    peers = pool[~panic[pool, t]]
    used = set()
    for rank, i in enumerate(choices[:2], 1):
        distance = abs(np.log(liq[peers] / liq[i])) + abs(np.log(vol[peers] / vol[i]))
        peer = next((j for j in peers[distance.argsort()] if j not in used), None)
        yield rank, "signal", i
        if peer is not None:
            used.add(peer)
            yield rank, "control", peer


def run(label, codes, dates):
    # Only price-derived signals are needed; skip loading the 2022 onward signal files.
    data, valid, hit = load(codes, dates, external=True)
    panic = hit["panic"]
    down = np.diff(data[:, :, 3], axis=1, prepend=np.nan) < 0
    breadth = (valid & down).sum(axis=0) / np.maximum(1, valid.sum(axis=0))
    coverage = pd.DataFrame(dict(pool=label, date=dates, listed=len(codes), valid=valid.sum(axis=0),
                                 breadth=breadth, candidates=(valid & panic).sum(axis=0)))
    rows = []
    for t, day in enumerate(dates[:-2]):
        if day < "2020" or day[:4] != dates[t+2][:4] or breadth[t] < .85:
            continue
        end = dates.searchsorted(str(int(day[:4])+1))
        for rank, group, j in match(data, valid, panic, t):
            assert valid[j, t] and panic[j, t] == (group == "signal")
            status, fills = replay(codes[j], data[j], dates, t, end, False)
            mapped = {r["rule"]: r for r in fills}
            for rule in RULES:
                trade = mapped.get(rule, {})
                if trade.get("exit_date"):
                    assert dates[t+1] < trade["exit_date"] < str(int(day[:4])+1)
                    assert trade["entry"] * 1.002 < trade["cap"] and trade["paid2"] <= 20000
                    assert trade["stress"] <= trade["net"]
                rows.append(dict(pool=label, year=day[:4], signal=day, date=dates[t+1],
                                 group=group, code=codes[j], rank=rank, rule=rule,
                                 status=status, **{k: trade.get(k) for k in
                                 ("exit_date", "clock", "blocked", "reason", "net", "stress")}))
    print(label, len(codes), len(rows), flush=True)
    return pd.DataFrame(rows), coverage[coverage.date >= "2020"]


def cluster(x):
    by_day = x.groupby(level=0).agg(["sum", "size"])
    if len(by_day) < 2:
        return np.nan, np.nan
    idx = np.random.default_rng(1216).integers(len(by_day), size=(5000, len(by_day)))
    totals = by_day.to_numpy()[idx].sum(axis=1)
    return np.quantile(totals[:, 0] / totals[:, 1], [.025, .975])


def stats(frame):
    for (pool, year, rule), df in frame.groupby(["pool", "year", "rule"]):
        matched = df.pivot(index=["signal", "rank"], columns="group", values="net")
        paired = matched.reindex(columns=["signal", "control"]).dropna()
        excess = paired.signal - paired.control
        elo, ehi = cluster(excess)
        for group, subset in df.groupby("group"):
            x = subset.set_index("signal").net.dropna()
            gain, loss = x[x > 0].mean(), -x[x < 0].mean()
            lo, hi = cluster(x)
            yield dict(pool=pool, year=year, rule=rule, group=group, orders=len(subset),
                       bought=subset.status.eq("bought").sum(), closed=len(x),
                       days=x.index.nunique(), wins=x.gt(0).mean(), payoff=gain/loss,
                       net=x.mean(), stress=subset.stress.mean(), lo=lo, hi=hi,
                       pairs=len(paired), matched_days=paired.index.get_level_values(0).nunique(),
                       signal_minus_control=excess.mean(), excess_lo=elo, excess_hi=ehi)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--limit", type=int)
    n = cli.parse_args().limit
    out = ROOT / "p5_earlier"
    if n:
        out /= f"pilot{n}"
    out.mkdir(parents=True, exist_ok=True)
    histories, pools, seen = [], [], set()
    for label in ("P2", "external"):
        codes, dates = universe(label == "external", None)
        codes = [c for c in codes if not c.startswith("30")][:n]
        assert not seen.intersection(codes)
        seen.update(codes)
        orders, coverage = run(label, codes, dates[dates < "2022"])
        histories.append(orders)
        pools.append(coverage)
    frame = pd.concat(histories, ignore_index=True)
    assert not frame.duplicated(["pool", "signal", "code", "rule"]).any()
    assert frame.groupby(["pool", "signal", "group", "rule"]).size().max() <= 2
    result = pd.DataFrame(stats(frame))
    write(frame, out / "orders.csv")
    write(pd.concat(pools, ignore_index=True), out / "coverage.csv")
    write(result, out / "summary.csv")
    print(result[result.group == "signal"].to_string(index=False))


if __name__ == "__main__":
    main()
