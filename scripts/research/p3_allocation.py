import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from p2_market_groups import market_labels
from p3_capital_book import simulate

ROOT = Path("artifacts/research")
MODES = ("base", "principal", "ten_only", "half", "filter", "risk", "bear_half", "pause", "flatten")


def candidate_sets(pilot):
    columns = ["signal_date", "fold", "pair_id", "group", "code"]
    events = pd.read_csv(ROOT / "p2_validation/events.csv", dtype={"code": str}, usecols=columns)
    signals = events.loc[events.group == "signal"]
    if pilot:
        signals = signals[(signals.fold == 1) & signals.signal_date.between("2026-01-01", "2026-03-31")].copy()
        signals["score"] = np.arange(len(signals))
        signals["low_vol20"] = -signals.score
    else:
        scores = pd.read_csv(ROOT / "p3_rank/quick.csv")
        signals = signals.merge(scores, on="pair_id", validate="1:1", how="left")
        assert np.isfinite(signals[["score", "low_vol20"]]).all().all()
    peers = events[events.group == "control"].drop_duplicates("pair_id").set_index("pair_id")
    signals["peer"] = signals.pair_id.map(peers.code)
    signals["shuffle"] = np.random.default_rng(20261216).random(len(signals))
    signals.signal_date = pd.to_datetime(signals.signal_date)
    return signals


def read_bars(code, calendar):
    path = Path("data/kline/cn-equity/day/qfq") / f"{code}.csv"
    df = pd.read_csv(path, usecols=["date", "open", "volume", "close", "low"], parse_dates=["date"])
    df = df.drop_duplicates("date", keep="last").set_index("date").reindex(calendar)
    df["previous"] = df.close.ffill().shift()
    return df[["open", "volume", "previous", "close", "low"]].to_numpy()


def sequences(frame, score, code):
    frame = frame.dropna(subset=[code]).sort_values([score, "code"], ascending=[False, True])
    return frame.groupby("session")[code].apply(lambda s: list(dict.fromkeys(s))).to_dict()


def run(pilot):
    folder = ROOT / ("p3_capital_pilot" if pilot else "p3_capital")
    folder.mkdir(exist_ok=True, parents=True)
    data = candidate_sets(pilot)
    labels = market_labels()
    assert set(labels.amv_lag1) == {"bull", "bear"}
    bear = labels.amv_lag1.eq("bear").to_numpy()
    data["session"] = data.signal_date.map(labels.session)
    assert data.session.notna().all()
    rows, curves = [], []
    for fold, group in data.groupby("fold"):
        codes = set(group.code) | set(group.peer.dropna())
        bars = {c: read_bars(c, labels.index) for c in sorted(codes)}
        for year, frame in group.groupby(group.signal_date.dt.year):
            days = labels.session[labels.index.year == year].tolist()
            if pilot:
                days = days[:60]
            baseline = sequences(frame, "score", "code")
            experiments = [(m, m, baseline) for m in MODES]
            for rank in ("low_vol20", "shuffle"):
                ranked = sequences(frame, rank, "code")
                experiments.extend([(rank, "base", ranked), ("pause_" + rank, "pause", ranked)])
            peers = sequences(frame, "score", "peer")
            experiments.extend([("no_signal", "base", peers), ("pause_peer", "pause", peers),
                                ("pause_ten", "pause_ten", baseline)])
            for label, mode, picks in experiments:
                for scale in (1, 2):
                    result, nav, exposure = simulate(days, bars, picks, bear, mode, scale)
                    rows.append(dict(year=year, fold=fold, mode=label, cost=scale, **result))
                    if scale == 1:
                        curves.append(pd.DataFrame(dict(day=labels.index[days], fold=fold, mode=label,
                                                        equity=nav, exposure=exposure)))
        print(f"fold {fold} complete: {len(rows)}", flush=True)
    summary = pd.DataFrame(rows)
    summary.to_csv(folder / "runs.csv", index=False, encoding="utf-8-sig")
    pd.concat(curves).to_csv(folder / "daily.csv", index=False, encoding="utf-8-sig")
    print(summary[summary.cost == 1].groupby("mode")[["ret", "drawdown", "exposure", "bought"]].mean())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    run(parser.parse_args().pilot)
