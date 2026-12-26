import numpy as np
import pandas as pd

from p3_allocation import ROOT
from p3_capital_book import CAPITAL, COST, buy_order, simulate


def check_paths():
    quote = np.tile([10., 1000., 10., 10., 9.8], (14, 1))
    days = list(range(len(quote)))
    bars = {"000001": quote}
    orders = {0: ["000001"]}
    bear = [False] * len(quote)

    def run(mode):
        return simulate(days, bars, orders, bear, mode)

    base, nav, exposure = run("base")
    assert exposure[0] == 0 and all(exposure[1:11]) and not any(exposure[11:])
    buy, sell = 1900 * 10.01, 1900 * 9.99
    net = sell - buy - COST.calculate_buy_cost(buy) - COST.calculate_sell_cost(sell)
    assert abs(nav[-1] - CAPITAL - net) < 1e-6 and base["sold_time"] == 1
    quote[11, 0] = 9
    blocked, _, exposure = run("base")
    assert blocked["sell_blocked"] == 1 and exposure[11] > 0 and exposure[12] == 0
    quote[1, 0] = 9.5
    assert run("filter")[0]["invalid_stop"] == 1 and run("risk")[0]["bought"] == 0
    quote[1, 0] = 11
    assert run("base")[0]["open_blocked"] == 1
    quote[1, 0] = 10
    quote[1, 3] = 9.7
    assert run("base")[0]["sold_stop"] == 1 and run("ten_only")[0]["sold_time"] == 1
    quote[1, 3] = 10
    bear[1] = True
    assert run("flatten")[0]["sold_market"] == 1 and run("pause")[0]["sold_time"] == 1
    bear[0] = True
    assert run("pause")[0]["orders"] == 0
    qty, paid = buy_order(10, 20000, 9, 500, 1)
    assert qty == 400 and paid - 400 * 9 < 500


def verify_runs():
    root = ROOT / "p3_capital"
    runs = pd.read_csv(root / "runs.csv")
    daily = pd.read_csv(root / "daily.csv", parse_dates=["day"])
    daily["year"] = daily.day.dt.year
    group = ["mode", "fold", "year"]
    assert not runs.duplicated(group + ["cost"]).any()
    assert not daily.duplicated(["day", "fold", "mode"]).any()
    assert len(runs) == 800 and len(daily) == 1199 * 5 * 16
    assert runs.groupby(["mode", "cost"]).size().eq(25).all()
    assert daily.exposure.between(0, 1).all() and daily.equity.gt(0).all()
    lookup = runs[runs.cost.eq(1)].set_index(group)
    for key, frame in daily.groupby(group):
        row = lookup.loc[key]
        assert np.isclose(frame.equity.iloc[-1] / CAPITAL - 1, row.ret)
        assert np.isclose((1 - frame.equity / frame.equity.cummax()).max(), row.drawdown)
    runs["stale_loss"] = runs.ret - runs.stale_value / CAPITAL
    means = runs.groupby(["mode", "cost"])[["ret", "exposure", "drawdown", "bought", "underwater", "stale_loss"]].mean()
    means.to_csv(root / "summary.csv", encoding="utf-8-sig")
    print(means.round(4).to_string())
    normal = runs[runs.cost == 1]
    by_year = normal.pivot_table(index="mode", columns="year", values="ret")
    by_year.to_csv(root / "annual.csv", encoding="utf-8-sig")
    print(by_year.round(4).to_string())
    print("stale terminal values", runs.stale_value.ne(0).sum())


if __name__ == "__main__":
    import sys

    check_paths()
    if "--paths-only" not in sys.argv:
        verify_runs()
