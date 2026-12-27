from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from p5_auction_book import INITIAL, replay
from p5_auction_inputs import LIMITS, ROOT, build


def drawdown(series):
    values = np.r_[INITIAL, series]
    return (values / np.maximum.accumulate(values) - 1).min()


def describe(rows, nav):
    ret = rows.ret.dropna()
    closed = rows.status == "closed"
    gain, loss = ret[ret > 0].mean(), ret[ret < 0].mean()
    return dict(orders=len(rows), closed=len(ret), held=rows.status.eq("held").sum(),
                unfilled=rows.status.eq("unfilled").sum(), missing=rows.status.eq("unavailable").sum(),
                floor=rows.floor.sum(), blocked=(rows.blocked > 0).sum(), gaps=(rows.missing > 0).sum(),
                mean=ret.mean(), median=ret.median(), q05=ret.quantile(.05), worst=ret.min(),
                win=(ret > 0).mean(), payoff=-gain / loss, double_mean=rows.stressed.mean(),
                ontime=(rows.loc[closed, "blocked"] +
                rows.loc[closed, "missing"]).eq(0).mean(), **account_results(nav))


def account_results(nav):
    stats = {}
    for metric in ["equity", "stressed"]:
        series = nav[metric]
        by_year = nav.groupby("year")[metric]
        # 仅在年度边界链接归一化曲线，各年席位与现金从同一基准重开。
        base = by_year.transform("last").where(nav.year.ne(nav.year.shift(-1)), INITIAL)
        curve = series * (base / INITIAL).cumprod().shift(1, fill_value=1.)
        stats[metric + "_linked"] = curve.iloc[-1] / INITIAL - 1
        stats[metric + "_dd"] = drawdown(curve)
    return stats


def run(size):
    days, codes, data, coverage = build(size)
    out = ROOT / "p5_auction"
    if size:
        out /= f"pilot_{size}"
    out.mkdir(parents=True, exist_ok=True)
    coverage.to_csv(out / "coverage.csv", index=False, encoding="utf-8-sig")
    orders, nav = [], []
    for year in range(2022, 2027):
        ix = [i for i, day in enumerate(days) if day.startswith(str(year))]
        for model in LIMITS:
            for kind in ("signal", "control"):
                o, v = replay(days, codes, data, ix, model, kind == "control")
                keys = dict(year=str(year), model=model, group=kind)
                orders.extend(dict(**keys, **row) for row in o)
                nav.extend(dict(**keys, **row) for row in v)
    orders, nav = pd.DataFrame(orders), pd.DataFrame(nav)
    orders.to_csv(out / "orders.csv", index=False, encoding="utf-8-sig")
    nav.to_csv(out / "nav.csv", index=False, encoding="utf-8-sig")
    stats = []
    for (model, kind), track in nav.groupby(["model", "group"]):
        rows = orders[(orders.model == model) & (orders.group == kind)]
        for year, values in [("all", track), *track.groupby("year")]:
            selected = rows if year == "all" else rows[rows.year == year]
            stats.append(dict(model=model, group=kind, year=year, **describe(selected, values)))
    summary = pd.DataFrame(stats)
    summary.to_csv(out / "summary.csv", index=False, encoding="utf-8-sig")
    print(summary[summary.year == "all"].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    run(parser.parse_args().limit)
