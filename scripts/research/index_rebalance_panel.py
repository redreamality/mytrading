from pathlib import Path
import argparse
import pandas as pd

DATA = Path("data/kline/cn-equity/day/qfq")
TARGET = Path("data/index_rebalance/panel.pkl")


def panel(limit):
    days = pd.read_csv("data/index/sh000300.csv").date
    days = pd.Index(days[days.between("2021-06-01", "2026-12-15")])
    assert days.is_unique and days.is_monotonic_increasing
    cols = {}
    paths = sorted(p for p in DATA.glob("*.csv") if p.stem.startswith(("0", "3", "6")))
    for p in paths[:limit]:
        df = pd.read_csv(p, usecols=["date", "open", "close", "volume", "high", "low"])
        df = df.drop_duplicates("date", keep="last").set_index("date").reindex(days)
        df = df.where((df.volume > 0) & (df.close > 0) & (df.open > 0))
        cols[p.stem] = df.assign(flat=df.high.eq(df.low))[["open", "close", "volume", "flat"]]
    print(len(cols), days[0], days[-1])
    return pd.concat(cols, axis=1).swaplevel(axis=1)


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("--limit", type=int)
    limit = arg.parse_args().limit
    prices = panel(limit)
    if not limit:
        prices.to_pickle(TARGET)
