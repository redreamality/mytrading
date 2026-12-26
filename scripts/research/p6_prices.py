from pathlib import Path

import numpy as np
import pandas as pd

from p5_orders import replay
from p5_overnight import write
from p5_raw import PATHS, PRICES
from p5_setups import DAY
from p6_pool import limits
from p6_regime import OUT


def snapshots():
    tables = []
    for path in Path("data/meta").glob("sina_close_quotes_*.csv"):
        table = pd.read_csv(path, dtype={"code": str}, usecols=["code","date",*PRICES])
        table = table[table.date.str.replace("-","").eq(path.stem[-8:])]
        tables.append(table.drop_duplicates("code").set_index(["code","date"]))
    return pd.concat(tables).sort_index() if tables else pd.DataFrame()


def check(positions, dates, extra):
    for code, rows in positions.groupby("code"):
        path = DAY/"none"/f"{code}.csv"
        bars = pd.read_csv(path, index_col="date")[PRICES] if path.exists() else pd.DataFrame(columns=PRICES)
        if code in extra.index:
            bars = bars.combine_first(extra.loc[code])
        base = np.zeros((len(dates), 8))
        base[:, :5] = bars.reindex(dates)[PRICES].to_numpy()
        actions = PATHS.xdxr_path(code=code)
        known = set(pd.read_csv(actions).date) if actions.exists() else set()
        for row in rows.itertuples():
            t = dates.get_loc(row.signal_date)
            info = dict(code=code, date=row.date, status=row.result, net=row.net, qty=row.qty,
                        action=any(row.date <= d <= (row.exit_date if row.result=="bought"
                                   else row.planned_exit) for d in known))
            if not (base[t:t+3, :5] > 0).all():
                yield dict(info, raw="missing")
                continue
            end = dates.searchsorted(str(int(row.year)+1))
            status, results = replay(code, base, dates, t, end, False,
                                     daily_limit=limits(row.planned_exit, [code])[0])
            if status != "bought" or row.result != "bought":
                yield dict(info, raw=status)
                continue
            rule = "open" if row.reason in ("open","touch") else "close"
            result = next(r for r in results if r["rule"] == rule)
            last = dates.get_loc(result["exit_date"]) if result["exit_date"] else end-1
            if not (base[t:last+1, :5] > 0).all():
                yield dict(info, raw="gap")
                continue
            yield dict(info, raw=status, raw_qty=result["qty"], raw_net=result["net"],
                       raw_stress=result["stress"], raw_exit=result["exit_date"])


if __name__ == "__main__":
    ledger = pd.read_csv(OUT/"ledger.csv", dtype={"code":str})
    stock = ledger.query("group == 'signal' and rule == 'defend' and scale == 1")
    days = pd.Index(pd.read_csv(OUT/"breadth.csv").date)
    frame = pd.DataFrame(check(stock, days, snapshots()))
    write(frame, OUT/"price_check.csv")
    common = frame.dropna(subset=["net","raw_net"])
    print(pd.crosstab(frame.status, frame.raw))
    print(common.groupby(common.date.str[:4])[["net","raw_net","raw_stress"]].mean().round(5))
    print(len(common), "pairs", common.action.sum(), "known actions")
    print(common[["net","raw_net","raw_stress"]].mean())
