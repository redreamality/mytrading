from pathlib import Path

import numpy as np
import pandas as pd

from p3_exit_study import RETURNS

OUT = Path("artifacts/research/p3_exit")


def interval(values, months):
    clustered = values.groupby(months).agg(["sum", "size"])
    indices = np.random.default_rng(1216).integers(len(clustered), size=(3000, len(clustered)))
    draws = clustered["sum"].to_numpy()[indices].sum(axis=1)
    counts = clustered["size"].to_numpy()[indices].sum(axis=1)
    return np.quantile(draws / counts, [.025, .975])


def summarize(df, sample):
    signals = df[df.group == "signal"].set_index("pair_id").sort_index()
    peers = df[df.group == "control"].set_index("pair_id").sort_index()
    assert signals.index.equals(peers.index)
    for variant in RETURNS:
        delta = signals[variant] - peers[variant]
        months = signals.signal_date.str[:7]
        low, high = interval(signals[variant] - signals.dynamic, months)
        elow, ehigh = interval(delta, months)
        yield dict(sample=sample, variant=variant, pairs=len(signals),
                   dates=signals.signal_date.nunique(), net=signals[variant].mean(),
                   median=signals[variant].median(), win=(signals[variant] > 0).mean(),
                   q05=signals[variant].quantile(.05), peer=peers[variant].mean(),
                   excess=delta.mean(), day_excess=delta.groupby(signals.signal_date).mean().mean(),
                   vs_dynamic=(signals[variant] - signals.dynamic).mean(),
                   vs_dynamic_lo=low, vs_dynamic_hi=high, excess_lo=elow, excess_hi=ehigh,
                   changed=((signals[variant] - signals.dynamic).abs() > 1e-8).sum())


def main():
    paths = pd.read_csv(OUT / "paths.csv", dtype={"code": str})
    good = paths[paths.path_status == "ok"].dropna(subset=RETURNS)
    good = good[good.groupby("pair_id").group.transform("size") == 2]
    assert good.groupby("pair_id").group.nunique().eq(2).all()
    rows = list(summarize(good, "all"))
    for field in ("year", "fold"):
        for key, frame in good.groupby(field):
            rows.extend(summarize(frame, f"{field}_{key}"))
    summary = pd.DataFrame(rows)
    summary.to_csv(OUT / "summary.csv", index=False, encoding="utf-8-sig")
    sig = good[good.group == "signal"]
    print(paths.groupby(["group", "path_status"]).size())
    print(summary.head(7).round(5).to_string(index=False))
    print(summary.pivot(index="sample", columns="variant", values="net").round(4).to_string())
    print("Average age", sig.age.mean(), "Blocked opens", good.blocked_opens.sum())
    print(sig.actual_reason.value_counts())


if __name__ == "__main__":
    main()
