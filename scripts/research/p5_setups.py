from pathlib import Path

import numpy as np
import pandas as pd

from mytrading.backtest.price_limit import limit_threshold
from mytrading.indicators import compute_bbi, compute_zx_lines
from p4_s1_detector import add_s1_fields

ROOT = Path("artifacts/research")
DAY = Path("data/kline/cn-equity/day")
END = "2026-12-15"
FIELDS = ("open", "high", "low", "close", "volume", "bbi", "zx", "s1", "liq", "vol")
MODELS = ("line", "double30", "bullish", "pullback", "breakout", "first_board",
          "reclaim", "day_strength", "discount", "night_strength", "panic",
          "capitulation", "quiet_dip", "panic_follow")


def fields(f, limit):
    c, o, h, l, v = (f[k] for k in ("close", "open", "high", "low", "volume"))
    bbi, (zx, yellow) = compute_bbi(f), compute_zx_lines(f)
    ret = c.pct_change(fill_method=None)
    high20 = h.shift().rolling(20).max()
    vol20 = v.shift().rolling(20).median()
    liquid = (c * v * 100).rolling(20).median()
    sigma = ret.rolling(20).std()
    turn = c >= l + .65 * (h - l)
    top = ret >= limit - .005
    trend = (bbi > yellow) & (bbi > bbi.shift(5))
    fresh = (v > 0) & (l > 0) & (h >= c) & (l <= c) & (o > 0) & (l <= o) & (h >= o)
    valid = (fresh.rolling(21).sum() == 21) & (liquid >= 5e7)
    valid &= c.notna().cumsum().gt(120) & (sigma > 0) & (c >= 3)
    f = f.assign(bbi=bbi, zx=zx, liq=liquid, vol=sigma, s1=add_s1_fields(f).s1)
    gap = (o / c.shift() - 1).rolling(20).mean()
    setups = {
        "night_strength": (gap >= .003) & ((c / o - 1).rolling(20).mean() <= 0),
        "panic": (ret <= -.05) & (ret > -limit + .005),
        "capitulation": (ret <= -limit + .005) & (h > c * 1.02),
        "quiet_dip": (c <= c.shift(5) * .92) & (v < vol20) & (gap.shift() >= 0),
        "panic_follow": (ret.shift() <= -.05) & (c > o) & (c >= (c.shift()+o.shift())/2),
        "pullback": trend & (c.shift() > bbi.shift()) & (l <= bbi) & (c > bbi)
                    & (v < vol20) & turn,
        "breakout": (c > high20) & (v >= 1.5 * vol20) & turn & ~top,
        "first_board": top & (top.shift().rolling(20).sum() == 0) & (l < c * .98),
        "reclaim": (l <= c.shift() * .96) & turn & (c < c.shift()) & (c < bbi),
        "day_strength": ((c / o - 1).rolling(20).mean() >= .005)
                        & ((o / c.shift() - 1).rolling(20).mean() <= -.003) & (c > bbi),
    }
    return f[list(FIELDS)].to_numpy(float), valid.to_numpy(), setups


def historical():
    line = pd.read_csv(ROOT / "p2_validation/events.csv", dtype={"code": str})
    line = line.loc[line.group == "signal", ["code", "signal_date"]].assign(model="line")
    other = pd.read_csv(ROOT / "p5_entries/signals.csv", dtype={"code": str})
    return {(code, model): set(g.signal_date) for (code, model), g in
            pd.concat([line, other]).groupby(["code", "model"])}


def load(codes, dates, external):
    hist = {} if external else historical()
    data = np.empty((len(codes), len(dates), len(FIELDS)), dtype=float)
    valid = np.zeros(data.shape[:2], dtype=bool)
    hit = {m: np.zeros_like(valid) for m in MODELS}
    for i, code in enumerate(codes):
        f = pd.read_csv(DAY / "qfq" / f"{code}.csv", index_col="date")
        f = f.loc[(f.index >= "2019-01-01") & (f.index <= END)].reindex(dates)
        data[i], valid[i], setups = fields(f, limit_threshold(code))
        for model, mask in setups.items():
            hit[model][i] = mask
        for model in MODELS[:3]:
            hit[model][i] = dates.isin(hist.get((code, model), set()))
        if i % 500 == 499:
            print(i + 1, "stocks", flush=True)
    delta = np.diff(data[:, :, 3], axis=1, prepend=np.nan)
    count = np.maximum(valid.sum(axis=0), 1)
    panic = (valid & (delta < 0)).sum(axis=0) / count >= .85
    rebound = (valid & (delta > 0)).sum(axis=0) / count >= .6
    hit["panic"] &= panic
    hit["panic_follow"] &= np.r_[False, panic[:-1]] & rebound
    return data, valid, hit


def schedule(data, valid, hit, codes, dates):
    liq, vol = data[:, :, -2], data[:, :, -1]
    limit = np.array([limit_threshold(code) for code in codes])
    for t, day in enumerate(dates[:-2]):
        if day < "2022" or day[:4] != dates[t + 2][:4]:
            continue
        pool = np.flatnonzero(valid[:, t])
        order = pool[np.argsort(-liq[pool, t], kind="stable")]
        # The plain discount check tests the two most liquid names vs similar names.
        hit["discount"][order[:2], t] = True
        for model, m in hit.items():
            picks = order[m[order, t]]
            used = set()
            for rank, i in enumerate(picks[:2], 1):
                peers = pool[~m[pool, t] & (limit[pool] == limit[i])]
                distance = abs(np.log(liq[peers, t] / liq[i, t])) + abs(np.log(vol[peers, t] / vol[i, t]))
                peer = next((j for j in peers[distance.argsort()] if j not in used), None)
                yield model, t, rank, i, peer, len(picks)
                used.add(peer)
