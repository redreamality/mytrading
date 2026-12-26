import argparse

import numpy as np
import pandas as pd

from p3_rank_scores import EVENTS, ROOT


def prepare(scores, horizon):
    events = pd.read_csv(EVENTS, dtype={"code": str})
    cal = pd.read_csv("data/index/sh000001.csv").date
    cal = sorted(set(cal[(cal >= "2022-01-01") & (cal <= "2026-12-15")]))
    offsets = {d: i for i, d in enumerate(cal[:-horizon-1]) if cal[i + horizon + 1][:4] == d[:4]}
    events = events[events.signal_date.isin(offsets)].copy()
    events["missing"] = events.entry_status.eq("filled") & events[f"ret{horizon}"].isna()
    events["blocked"] = events.entry_status.ne("filled")
    events["net"] = events[f"ret{horizon}"].fillna(0.)
    assert events.loc[events.blocked, "net"].eq(0).all()
    signals = events[events.group == "signal"].merge(scores, on="pair_id", how="left", validate="one_to_one")
    assert signals.score.notna().all() and signals.low_vol20.notna().all()
    assert not signals.duplicated(["signal_date", "code"]).any()
    signals["session"] = signals.signal_date.map(offsets)
    peers = events[events.group == "control"].groupby("pair_id")[["net", "missing", "blocked"]].mean()
    signals = signals.join(peers.add_prefix("peer_"), on="pair_id")
    assert signals.peer_net.notna().all()
    return signals


def by_day(signals, slots):
    frame = signals[signals.groupby("session").code.transform("size") > slots]
    metrics = ["net", "missing", "blocked", "peer_net", "peer_missing", "peer_blocked"]
    day = frame.groupby("session").signal_date.first().to_frame()
    for name in ("score", "low_vol20", "random"):
        if name == "random":
            chosen = frame
        else:
            ranked = frame.sort_values([name, "code"], ascending=[False, True])
            chosen = ranked.groupby("session").head(slots)
            assert chosen.groupby("session").size().eq(slots).all()
        day = day.join(chosen.groupby("session")[metrics].mean().add_prefix(name + "_"))
    return day


def nonoverlap(day, horizon):
    chosen, next_date = [], -1
    for session in day.index:
        if session >= next_date:
            chosen.append(session)
            next_date = session + horizon + 1
    return day.loc[chosen]


def verify_ranks(scores):
    ref = pd.read_csv(ROOT / "quick.csv")
    assert ref.pair_id.is_unique and set(ref.pair_id) == set(scores.pair_id)
    paired = scores.merge(ref, on="pair_id", suffixes=("", "_fast"), validate="one_to_one")
    paired["day"] = paired.pair_id.str[:10]
    assert paired.low_vol20.eq(paired.low_vol20_fast).all()
    error = (paired.score - paired.score_fast).abs()
    ordered = paired.sort_values("pair_id")
    ranks = ordered.groupby("day")[["score", "score_fast"]].rank("first", ascending=False)
    changed = ranks.score != ranks.score_fast
    audit = dict(events=len(scores), max_error=error.max(), differences=(error > 1e-8).sum())
    for slots in (1, 3, 5):
        audit[f"changed_top{slots}"] = ranks.loc[changed & (ranks.score <= slots)].index.size
    print(audit)
    pd.DataFrame([audit]).to_csv(ROOT / "score_check.csv", encoding="utf-8-sig", index=False)


def summary(day, slots, horizon, sample):
    for year, sub in [("all", day), *day.groupby(day.signal_date.str[:4])]:
        for name in ("score", "low_vol20", "random"):
            net = sub[name + "_net"]
            missing = sub[name + "_missing"]
            spread = net - sub.random_net
            yield dict(sample=sample, year=year, slots=slots, horizon=horizon, method=name,
                       days=len(sub), net=net.mean(), peer=sub[name + "_peer_net"].mean(),
                       excess=(net - sub[name + "_peer_net"]).mean(),
                       lift=spread.mean(), lift_median=spread.median(), blocked=sub[name + "_blocked"].mean(),
                       unresolved=missing.mean(), stress_lift=(spread - .1 * (missing - sub.random_missing)).mean())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    quick = parser.parse_args().quick
    scores = pd.read_csv(ROOT / ("quick.csv" if quick else "scores.csv"))
    if not quick and (ROOT / "quick.csv").exists():
        verify_ranks(scores)
    rows = []
    for horizon in (5, 10, 20):
        signals = prepare(scores, horizon)
        for slots in (1, 3, 5):
            day = by_day(signals, slots)
            sparse = nonoverlap(day, horizon)
            assert np.all(np.diff(sparse.index) > horizon)
            rows.extend(summary(day, slots, horizon, "daily"))
            rows.extend(summary(sparse, slots, horizon, "sparse"))
            if (slots, horizon) == (3, 10):
                day["sparse"] = day.index.isin(sparse.index)
                day.to_csv(ROOT / "daily.csv", encoding="utf-8-sig", index=False)
    result = pd.DataFrame(rows)
    result.to_csv(ROOT / "summary.csv", encoding="utf-8-sig", index=False)
    print(result.query("slots==3 & horizon==10 & year=='all'").to_string(index=False))


if __name__ == "__main__":
    main()
