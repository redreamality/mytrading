from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("artifacts/research/index_rebalance")
DATA = Path("data/index_rebalance")
KEYS = ["effective", "code"]


def features(prices, g):
    g = g.set_index("code")
    a = prices.index.get_loc(g.announcement.iloc[0])
    end = prices.index.get_loc(g.last_close.iloc[0])
    c = prices["close"].reindex(columns=g.index)
    v = prices["volume"].reindex(columns=g.index)
    prior = c.iloc[a-20:a+1]
    g["sigma"] = prior.pct_change(fill_method=None).std().where(prior.count() == 21)
    g["pre5"] = c.iloc[a] / c.iloc[a-5] - 1
    g["volume_ratio"] = v.iloc[a-4:a+1].mean() / v.iloc[a-19:a+1].mean()
    entry = prices["open"].iloc[a+1].reindex(g.index)
    g["worst_close"] = (c.iloc[a+1:end+1].min() / entry - 1).clip(upper=0)
    g["late"] = c.iloc[end] / prices["open"].iloc[a+2].reindex(g.index).mask(
        prices["flat"].iloc[a+2].reindex(g.index).ne(False)) - 1
    return g.reset_index()


def profiles():
    rows = pd.read_csv(OUT / "events.csv", dtype={"code": str})
    rows = rows[rows.effective.str[5:7].isin(["06", "12"])]
    rows = rows[~((rows.index_name == "创业板50") & (rows.effective < "2025-12"))]
    first = rows[rows.announcement == rows.groupby(KEYS).announcement.transform("min")].copy()
    first["indexes"] = first.groupby(KEYS).index_name.transform(lambda x: "|".join(sorted(x)))
    first["multi"] = first.groupby(KEYS).code.transform("size").ge(2)
    first = first.drop_duplicates(KEYS)
    prices = pd.read_pickle(DATA / "panel.pkl")
    df = pd.concat(features(prices, g) for _, g in first.groupby(["effective", "announcement"]))
    moves = pd.read_csv(DATA / "csi_moves.csv", dtype=str).rename(columns={"index_name": "to_index"})
    df = df.merge(moves, how="left", on=KEYS, validate="1:1")
    assert all(r.to_index in r.indexes for r in df.dropna(subset=["to_index"]).itertuples())
    order = {"中证1000": 1, "中证500": 2, "沪深300": 3}
    change = df.to_index.map(order) - df.from_index.map(order)
    df["route"] = np.select([change > 0, change < 0, df.from_index.eq("外部")],
                            ["升档", "降档", "外部"], default="其他")
    df["peer_diff"] = df.drift - df.groupby(["effective", "announcement"]).drift.transform("mean")
    df["period"] = np.where(df.effective < "2025", "early", "later")
    return df


if __name__ == "__main__":
    df = profiles()
    df.to_csv(OUT / "profiles.csv", index=False, encoding="utf-8-sig")
    print(df.groupby("period").drift.agg(["size", "count"]))
