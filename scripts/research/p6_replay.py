import argparse

import pandas as pd

from mytrading.indicators import compute_bbi
from p5_metrics import enrich, interval, stats
from p5_orders import replay
from p5_overnight import write
from p5_setups import DAY
from p6_pool import limits
from p6_regime import OUT


def events(picks, daily, kind="qfq"):
    dates = daily.index
    for code, rows in picks.groupby("code"):
        file = DAY/kind/f"{code}.csv"
        if not file.exists():
            continue
        f = pd.read_csv(file, index_col="date").reindex(dates)
        f["bbi"], f["zx"], f["s1"] = compute_bbi(f), 0., 0.
        data = f["open high low close volume bbi zx s1".split()].to_numpy(float)
        for row in rows.itertuples(index=False):
            t = dates.get_loc(row.signal_date)
            if t+2 >= len(dates) or dates[t][:4] != dates[t+2][:4]:
                continue
            if not data[t, 3] > 0:
                continue
            end = dates.searchsorted(str(int(dates[t][:4])+1))
            status, trades = replay(code, data, dates, t, end, False, daily_limit=limits(dates[t+2], [code])[0])
            meta = dict(**row._asdict(), date=dates[t+1], planned_exit=dates[t+2], status=status)
            if not trades:
                yield dict(meta, rule="rejected")
                continue
            turn = daily.visible_turn.iloc[t+1] == True
            options = {x["rule"]: x for x in trades}
            for name, choice in [("close","close"), ("open","open"), ("touch","touch"),
                                 ("turn","open" if turn else "close"),
                                 ("defend","open" if turn else "touch")]:
                yield dict(meta, **dict(options[choice], rule=name), turn=turn)


def summarize(f):
    for level in (.75, .85):
        for side in ("all", "bull", "bear"):
            gate = f.down.ge(level) & (f.regime.eq(side) if side != "all" else True)
            for (model, group, rule), g in f[gate].groupby(["model", "group", "rule"]):
                yield dict(level=level, gate=side, model=model, group=group, rule=rule,
                           **stats(g), **interval(g, "net"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--pilot", type=int)
    cli.add_argument("--review", action="store_true")
    args = cli.parse_args()
    dest = OUT/f"pilot{args.pilot}" if args.pilot else OUT
    daily = pd.read_csv(dest/"breadth.csv", index_col="date")
    picks = pd.read_csv(dest/"pool.csv", dtype={"code":str})
    stage = "review" if args.review else "dev"
    picks = picks[picks.signal_date.ge("2025") == args.review]
    rows = pd.DataFrame(events(picks, daily))
    write(rows, dest/f"orders_{stage}.csv")
    f = enrich(rows[rows.status.eq("bought")].reset_index(drop=True))
    s = pd.DataFrame(summarize(f))
    s["qualified"] = ((s.dates >= 50) & (s.win >= .50) & (s.payoff >= 1.2) & (s.stress > 0)
                      & (s.edge > 0) & (s.net_omit_best > 0))
    write(s, dest/f"selection_{stage}.csv")
    best = s[s.group.eq("signal")].sort_values(["qualified", "net_omit_best"], ascending=False)
    print("eligible:", s.qualified.sum(), "of", len(best))
    print(best["level gate model rule dates closed win payoff net stress edge net_omit_best".split()]
          .head(8).round(4).to_string(index=False))
