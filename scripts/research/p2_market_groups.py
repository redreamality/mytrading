from argparse import ArgumentParser
from pathlib import Path

import numpy as np
import pandas as pd

from mytrading.market_data.active_market_regime import build_active_market_regime_states

OUT = Path("artifacts/research/p2_market")
EVENTS = Path("artifacts/research/p2_validation/events.csv")
SPLITS = {"ma5_20": ("up", "other"), "amv_lag1": ("bull", "bear")}


def read_prices(file):
    df = pd.read_csv(file, usecols=["date", "close"], parse_dates=["date"])
    if not df.date.is_monotonic_increasing or not df.date.is_unique:
        raise ValueError(f"Out of order or duplicate dates in {file}")
    if not (np.isfinite(df.close) & (df.close > 0)).all():
        raise ValueError(f"Invalid closing prices in {file}")
    return df


def market_labels():
    sh = read_prices("data/index/sh000001.csv").set_index("date")
    amv = read_prices("data/active_market_value/0amv_daily.csv")
    states = build_active_market_regime_states(amv)
    amv.index = pd.to_datetime([s.date for s in states])
    amv["label"] = [s.regime for s in states]
    labels = pd.DataFrame(index=sh.index)
    labels["ma5_20"] = np.where(sh.close.rolling(5).mean() > sh.close.rolling(20).mean(), "up", "other")
    # The local AMV close may not have arrived by the decision cut-off.
    labels["amv_lag1"] = amv.label.reindex(sh.index).shift(1).fillna("missing")
    labels = labels.loc["2022-01-01":"2026-12-15"]
    labels["session"] = np.arange(len(labels))
    print("AMV through", amv.index.max(), "SH through", labels.index.max())
    for split in SPLITS:
        print(pd.crosstab(labels.index.year, labels[split]))
    return labels


def paired_days(events, horizon):
    idx = ["signal_date", "pair_id"]
    ret = f"ret{horizon}"
    signals = events.loc[events.group == "signal"].set_index(idx, verify_integrity=True)
    controls = events.loc[events.group == "control"].groupby(idx)[ret].mean()
    pairs = pd.DataFrame({"signal": signals[ret], "control": controls.reindex(signals.index)})
    counts = pairs.groupby(level=0).agg(signals=("signal", "size"), available=("signal", "count"))
    valid = pairs.dropna()
    means = valid.groupby(level=0).agg(pairs=("signal", "size"), signal=("signal", "mean"),
                                      control=("control", "mean"))
    means["excess"] = means.signal - means.control
    df = counts.join(means)
    df["pairs"] = df.pairs.fillna(0).astype(int)
    return df


def monthly_interval(sample, split, values):
    # Keep the two groups together within each resampled calendar month.
    month = sample.index.to_period("M")
    rng = np.random.default_rng(20261215)
    indices = rng.integers(month.nunique(), size=(5000, month.nunique()))
    estimates = []
    for label in values:
        subset = sample.excess.where(sample[split] == label)
        blocks = subset.groupby(month).agg(["sum", "count"])
        counts = blocks["count"].to_numpy()[indices].sum(axis=1)
        sums = blocks["sum"].to_numpy()[indices].sum(axis=1)
        estimates.append(np.divide(sums, counts, out=np.full(len(counts), np.nan), where=counts > 0))
    return np.nanquantile(estimates[0] - estimates[1], [.025, .975])


def compare(sample, horizon, window, rows, deltas):
    for split, values in SPLITS.items():
        context = dict(window=window, horizon=horizon, split=split)
        for label, df in sample.groupby(split):
            valid = df.dropna(subset=["excess"])
            rows.append(dict(**context, label=label, signal_days=len(df), matched_days=len(valid),
                             signals=df.signals.sum(), available=df.available.sum(), pairs=df.pairs.sum(),
                             mean_signal=valid.signal.mean(), mean_control=valid.control.mean(),
                             mean_excess=valid.excess.mean(), median_excess=valid.excess.median(),
                             positive_share=(valid.excess > 0).mean()))
        means = sample.groupby(split).excess.mean().reindex(values)
        if means.isna().any():
            continue
        low, high = monthly_interval(sample, split, values)
        by_offset = sample.groupby([sample.session % horizon, split]).excess.mean().unstack()
        spread = (by_offset[values[0]] - by_offset[values[1]]).dropna()
        deltas.append(dict(**context, contrast="-".join(values), difference=means.iloc[0] - means.iloc[1],
                           low=low, high=high, offsets=len(spread), positive_offsets=(spread > 0).sum(),
                           offset_min=spread.min(), offset_max=spread.max()))


def analyze(labels, path, out):
    events = pd.read_csv(path, parse_dates=["signal_date", "entry_date"], dtype={"code": str})
    if not events.signal_date.isin(labels.index).all() or events.pair_id.isna().any():
        raise ValueError("Missing market labels or pair ids")
    entered = events.entry_date.notna()
    next_day = labels.index.to_series().shift(-1)
    if (events.loc[entered, "entry_date"] != events.loc[entered, "signal_date"].map(next_day)).any():
        raise ValueError("Entry outside next session")
    if not entered[events[["ret5", "ret10", "ret20"]].notna().any(axis=1)].all():
        raise ValueError("Return with no recorded entry")
    rows, deltas, daily = [], [], []
    for h in (5, 10, 20):
        sample = paired_days(events, h).join(labels)
        daily.append(sample.assign(horizon=h))
        compare(sample, h, "all", rows, deltas)
        for year, frame in sample.groupby(sample.index.year):
            compare(frame, h, year, rows, deltas)
    out.mkdir(parents=True, exist_ok=True)
    for name, df in [("days", pd.concat(daily).reset_index()), ("groups", pd.DataFrame(rows)),
                     ("contrasts", pd.DataFrame(deltas))]:
        df.to_csv(out / f"{name}.csv", index=False, encoding="utf-8-sig")
        if name != "days":
            print(df.loc[df.horizon == 10].to_string(index=False))


def main():
    parser = ArgumentParser()
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    labels = market_labels()
    if args.audit_only:
        return
    if args.pilot:
        analyze(labels, OUT.parent / "p2_pilot_50/events.csv", OUT / "pilot")
    else:
        analyze(labels, EVENTS, OUT)


if __name__ == "__main__":
    main()
