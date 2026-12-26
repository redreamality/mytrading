import argparse
from collections import defaultdict

import pandas as pd

from p5_overnight import universe, write
from p5_setups import DAY, ROOT

RULES = ["open", "close", "guard", "guard_touch", "guard_no_line", "guard_no_s1", "take3",
         "giveback", "touch", "below"]


def book(rows, marks, double=False, capital=100000):
    cash = peak = capital
    held, curve, log = {}, [], []
    planned = defaultdict(list)
    for r in rows.itertuples(index=False):
        planned[r.date].append(r)
    for date in marks.index:
        reserve = cash
        slots = 5 - len(held)
        for r in sorted(planned[date], key=lambda x: x.rank):
            if r.code in held:
                outcome = "held"
            elif slots < 1 or reserve < 20000:
                outcome = "capacity"
            else:
                # Both orders are frozen before the opening auction.
                slots -= 1
                reserve -= 20000
                outcome = r.status
                if r.status == "bought":
                    paid, pnl = (r.paid2, r.pnl2) if double else (r.paid, r.pnl)
                    assert 0 < paid <= 20000 and cash >= paid
                    held[r.code] = (r.exit_date, paid + pnl, r.qty)
                    cash -= paid
            log.append((date, r.code, outcome))
        for code, (due, proceeds, _) in list(held.items()):
            if due == date:
                cash += proceeds
                del held[code]
        market = sum(marks.at[date, code] * qty for code, (_, _, qty) in held.items())
        assert pd.notna(market) and cash >= 0 and len(held) <= 5
        peak = max(peak, market + cash)
        curve.append((date, cash, market, len(held), (market + cash)/peak-1))
    return curve, log


def accounts(orders, trades, marks, out):
    curve, ledger, annual = [], [], []
    keys = ["model", "group", "date", "code", "rank"]
    plans = orders[keys + ["status"]].merge(pd.DataFrame({"rule": RULES}), how="cross")
    cols = keys + ["rule", "qty", "exit_date", "paid", "pnl", "paid2", "pnl2"]
    rows = plans.merge(trades[cols], on=keys + ["rule"], how="left", validate="1:1")
    groups = rows.groupby(["model", "group", "rule", rows.date.str[:4]])
    for key, g in groups:
        days = marks.loc[key[-1]+"-01":key[-1]+"-12-31"]
        for scale in (1, 2):
            daily, log = book(g, days, scale == 2)
            tag = (*key, scale)
            curve.extend(tag + line for line in daily)
            ledger.extend(tag + line for line in log)
            _, cash, market, pending, _ = daily[-1]
            annual.append((*tag, (market+cash)/100000-1, min(x[-1] for x in daily),
                           sum(x[-1]=="bought" for x in log), pending))
    tag = ["model", "group", "rule", "year", "cost"]
    for values, cols, name in [
        (annual, ["return", "drawdown", "fills", "pending"], "accounts.csv"),
        (curve, ["date", "cash", "market", "positions", "drawdown"], "curve.csv.gz"),
        (ledger, ["date", "code", "outcome"], "ledger.csv.gz"),
    ]:
        write(pd.DataFrame(values, columns=tag+cols), out / name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--external", action="store_true")
    external = cli.parse_args().external
    out = ROOT / ("p5_overnight_external" if external else "p5_overnight")
    orders, trades = [pd.read_csv(out / name, dtype={"code": str})
                      for name in ("orders.csv", "trades.csv.gz")]
    _, dates = universe(external, None)
    prices = {c: pd.read_csv(DAY / "qfq" / f"{c}.csv", index_col="date",
                             usecols=["date", "close"]).close for c in trades.code.unique()}
    accounts(orders, trades, pd.DataFrame(prices, index=dates).ffill(), out)
