import argparse

import pandas as pd

from p5_orders import replay
from p5_setups import DAY, END, ROOT, load, schedule

PREFIXES = ("000", "001", "002", "003", "600", "601", "603", "605", "300", "301")


def universe(external, limit):
    p2 = set(pd.read_csv(ROOT / "p2_validation/pool.csv", dtype=str).code)
    files = {p.stem for p in (DAY / "qfq").glob("*.csv") if p.stem.startswith(PREFIXES)}
    codes = sorted(files - p2 if external else files & p2)[:limit]
    dates = pd.Index(pd.read_csv("data/index/sh000001.csv").date)
    return codes, dates[(dates >= "2019") & (dates <= END)]


def run(out, codes, dates, external):
    out.mkdir(parents=True, exist_ok=True)
    data, valid, hit = load(codes, dates, external)
    plans, trials = [], []
    for model, t, rank, i, peer, count in schedule(data, valid, hit, codes, dates):
        end = dates.searchsorted(str(int(dates[t][:4]) + 1))
        for group, j in (("signal", i), ("control", peer)):
            if j is None:
                continue
            status, rows = replay(codes[j], data[j], dates, t, end, model == "discount")
            meta = dict(model=model, group=group, rank=rank, code=codes[j], signal_date=dates[t],
                        date=dates[t+1], planned_exit=dates[t+2], status=status, candidates=count)
            plans.append(meta)
            trials.extend({**meta, **row} for row in rows)
    orders = pd.DataFrame(plans)
    trades = pd.DataFrame(trials)
    print("codes", len(codes), "eligible", valid[:, dates >= "2022"].any(axis=1).sum(),
          "orders", len(orders), "rows", len(trades), flush=True)
    write(orders, out / "orders.csv")
    write(trades, out / "trades.csv.gz")
    write(pd.DataFrame(dict(date=dates, pool=valid.sum(axis=0))), out / "coverage.csv")
    return orders, trades, data


def write(f, path):
    f.to_csv(path, index=False, encoding="utf-8-sig", float_format="%.10g",
             compression={"method": "gzip", "compresslevel": 2} if path.suffix == ".gz" else None)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--limit", type=int)
    cli.add_argument("--external", action="store_true")
    args = cli.parse_args()
    suffix = "_external" if args.external else ""
    out = ROOT / ("p5_overnight" + suffix + (f"_{args.limit}" if args.limit else ""))
    codes, dates = universe(args.external, args.limit)
    orders, trades, data = run(out, codes, dates, args.external)
    from p5_cash import accounts
    marks = pd.DataFrame(data[:, :, 3].T, index=dates, columns=codes).ffill()
    accounts(orders, trades, marks, out)


if __name__ == "__main__":
    main()
