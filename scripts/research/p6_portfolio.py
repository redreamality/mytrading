import pandas as pd

from p5_cash import book
from p5_overnight import write
from p5_setups import DAY
from p6_etf import ETF, FUNDS, evaluate, fees
from p6_regime import OUT


def stocks():
    f = pd.concat(pd.read_csv(OUT/f"orders_{stage}.csv", dtype={"code": str}) for stage in ("dev","review"))
    f = f[f.model.eq("liquid") & f.down.ge(.85)].copy()
    rejected = f[f.rule.eq("rejected")]
    return pd.concat([f[f.status.eq("bought")]] + [rejected.assign(rule=r)
                     for r in ("open","close","turn","touch","defend")], ignore_index=True)


def etfs():
    x = pd.read_csv(OUT/"etf_trades.csv", dtype={"code":str})
    f = x[x.visible_down.ge(.85)].copy()
    f["exit_date"] = f.end
    f["group"], f["status"] = "basket", "bought"
    f["rank"] = f.code.map({code:i for i,code in enumerate(FUNDS,1)})
    buy = f.entry*f.qty
    for scale, key, field in [(1,"","net"), (2,"2","stress")]:
        f[f"paid{key}"] = buy+fees(buy, scale)
        f[f"pnl{key}"] = f[f"paid{key}"]*f[field]
    return f


def histories(f, folder, days):
    prices = {code:pd.read_csv(folder/f"{code}.csv", index_col="date", usecols=["date","close"]).close
              for code in f.code.unique()}
    return pd.DataFrame(prices, index=days).ffill()


def realized(g):
    pnl = g.groupby("date")[["paid","pnl","paid2","pnl2"]].sum()
    panel = pd.DataFrame(dict(net=pnl.pnl/pnl.paid, stress=pnl.pnl2/pnl.paid2)).reset_index()
    for label, p in [("dev",panel[panel.date<"2025"]), ("review",panel[panel.date>="2025"]),
                     ("all",panel), *panel.groupby(panel.date.str[:4])]:
        if not p.empty:
            yield dict(period=label, **evaluate(p))


def account(f, marks, group, rule, scale):
    ledger, nav, summary = [], [], []
    for year, g in f.groupby(f.date.str[:4]):
        days = marks.loc[year+"-01":year+"-12-31"]
        curve, log = book(g, days, double=scale==2)
        tag = dict(group=group, rule=rule, year=year, scale=scale)
        records = pd.DataFrame(log, columns=["date","code","result"])
        records = g.merge(records, on=["date","code"], validate="1:1").assign(**tag)
        balance = pd.DataFrame(curve, columns=["date","cash","value","held","dd"]).assign(**tag)
        fills = records[records.result.eq("bought")]
        assert not balance.held.iloc[-1]
        end = balance.cash.iloc[-1]
        assert abs(end-100000-fills["pnl2" if scale==2 else "pnl"].sum()) < .01
        summary.append(dict(**tag, plans=len(g), count=len(fills), end=end, gain=end/100000-1,
                            dd=balance.dd.min(), blocked=fills.exit_date.gt(
                                fills.planned if group == "basket" else fills.planned_exit).sum()))
        ledger.append(records)
        nav.append(balance)
    return pd.concat(ledger), pd.concat(nav), summary


def main():
    days = pd.Index(pd.read_csv(OUT/"breadth.csv").date)
    logs, curves, annual, stats = [], [], [], []
    for frame, path in [(stocks(), DAY/"qfq"), (etfs(), ETF)]:
        marks = histories(frame, path, days)
        for (group, rule), g in frame.groupby(["group","rule"]):
            for scale in (1,2):
                ledger, nav, years = account(g, marks, group, rule, scale)
                logs.append(ledger)
                curves.append(nav)
                annual.extend(years)
                if scale == 1:
                    done = ledger[ledger.result.eq("bought")]
                    stats.extend(dict(group=group, rule=rule, **x) for x in realized(done))
    write(pd.concat(logs), OUT/"ledger.csv")
    write(pd.concat(curves), OUT/"nav.csv.gz")
    write(pd.DataFrame(annual), OUT/"years.csv")
    metrics = pd.DataFrame(stats)
    write(metrics, OUT/"rounds.csv")
    show = metrics.query("period in ['dev','review','all'] and rule in ['defend','close']")
    print(show.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
