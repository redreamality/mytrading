from pathlib import Path

import numpy as np
import pandas as pd

from p5_auction_inputs import features, LIMITS, QUOTES


def main():
    root = Path("artifacts/research/p5_auction")
    nav = pd.read_csv(root / "nav.csv")
    orders = pd.read_csv(root / "orders.csv", dtype={"code": str})
    assert (orders.signal < orders.entry).all()
    closed = orders.loc[orders.status == "closed"].copy()
    assert (closed.entry < closed.exit_day).all()
    assert (closed.price < closed.limit).all()
    assert nav.holdings.max() <= 5 and nav.cash.min() >= 0
    for (year, model, group), events in closed.groupby(["year", "model", "group"]):
        final = nav[(nav.year == year) & (nav.model == model) & (nav.group == group)].iloc[-1]
        assert final.holdings == 0
        assert abs(final.equity - 100000 - (events.ret * events.cost).sum()) < 1e-6
        assert abs(final.stressed - 100000 - (events.stressed * events.double_cost).sum()) < 1e-6
        amount = events.qty * events["limit"]
        assert (amount < 20000).all()
    sample = pd.read_csv(QUOTES / "000001.csv")
    full, prefix = features(sample), features(sample.iloc[:-240])
    for k in [*LIMITS, "rank"]:
        np.testing.assert_allclose(full[k].iloc[:-240], prefix[k], equal_nan=True)
    signal = closed[closed.group == "signal"]
    print(signal.groupby(["model", "floor"]).ret.agg(["mean", "count"]))
    print(signal.assign(delayed=signal.blocked.gt(0)).groupby(["model", "delayed"]).ret.mean())


if __name__ == "__main__":
    main()
