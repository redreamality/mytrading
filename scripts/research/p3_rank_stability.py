import argparse

import numpy as np
import pandas as pd

from p3_rank_comparison import by_day, prepare
from p3_rank_scores import ROOT


def phases(day):
    for offset in range(11):
        sample = day[day.index % 11 == offset]
        assert np.all(np.diff(sample.index) > 10)
        for name in ("score", "low_vol20"):
            gain = sample[f"{name}_net"] - sample.random_net
            yield dict(offset=offset, method=name, days=len(sample), lift=gain.mean(),
                       excess=(sample[f"{name}_net"] - sample[f"{name}_peer_net"]).mean())


def rejections(frame):
    for method in ("score", "low_vol20", "random"):
        chosen = frame
        if method != "random":
            ordered = frame.sort_values([method, "code"], ascending=[False, True])
            chosen = ordered.groupby("session").head(3)
        shares = pd.crosstab(chosen.session, chosen.entry_status, normalize="index")
        assert np.allclose(shares.sum(axis=1), 1.)
        yield dict(method=method, **shares.mean().to_dict())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    scores = pd.read_csv(ROOT / ("quick.csv" if p.parse_args().quick else "scores.csv"))
    frame = prepare(scores, 10)
    days = by_day(frame, 3)
    shifts = pd.DataFrame(phases(days))
    assert shifts.days.sum() == 2 * len(days)
    shifts.to_csv(ROOT / "phases.csv", index=False, encoding="utf-8-sig")
    counts = pd.DataFrame(rejections(frame[frame.session.isin(days.index)])).fillna(0.)
    counts.to_csv(ROOT / "entry.csv", index=False, encoding="utf-8-sig")
    print(counts.to_string(index=False))
    print(shifts.groupby("method").lift.agg(["min", "median", "max", lambda x: (x > 0).sum()]))


if __name__ == "__main__":
    main()
