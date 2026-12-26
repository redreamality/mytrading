from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("artifacts/research")
QUOTES = Path("data/kline/cn-equity/day/none")
LIMITS = dict(momentum=96, defensive=98, premium=100)


def features(f):
    close = f.close
    aligned = close.rolling(21).count() == 21
    liq = f.amount.rolling(20).median()
    eligible = (aligned & (close.notna().cumsum() >= 120)
                & close.between(5, 100) & (liq >= 1e8))
    trend = close > close.rolling(20).mean()
    gaps = f.open / close.shift() - 1
    return dict(
        open=f.open, close=close, rank=liq.where(eligible),
        momentum=trend & (close >= close.shift(20) * 1.15),
        defensive=trend & (close.pct_change(fill_method=None).rolling(20).std() <= .015),
        premium=((gaps > 0).rolling(20).sum() >= 12) & (gaps.rolling(20).mean() > .002),
    )


def build(size):
    pool = pd.read_csv(ROOT / "p2_validation/pool.csv", dtype=str)
    codes = pool.code[pool.code.str.startswith(("000", "001", "002", "003", "600", "601", "603", "605"))]
    codes = sorted(codes.head(size) if size else codes)
    calendar = pd.read_csv("data/index/sh000001.csv", usecols=["date"]).date
    days = sorted(set(calendar[calendar.between("2019-01-01", "2026-05-18")]))
    data = {k: np.full((len(days), len(codes)), np.nan) for k in ("open", "close", "rank")}
    data.update({k: np.zeros((len(days), len(codes)), dtype=bool) for k in LIMITS})
    coverage = []
    for n, code in enumerate(codes):
        path = QUOTES / f"{code}.csv"
        if not path.exists():
            coverage.append((code, "", "", 0))
            continue
        frame = pd.read_csv(path, usecols=["date", "open", "close", "amount", "volume"])
        frame = frame.drop_duplicates("date", keep="last").set_index("date").reindex(days)
        frame = frame.where((frame.volume > 0) & (frame.open > 0) & (frame.close > 0))
        c = frame.close
        coverage.append((code, c.first_valid_index(), c.last_valid_index(), c.count()))
        for k, series in features(frame).items():
            data[k][:, n] = series.to_numpy()
    return days, np.array(codes), data, pd.DataFrame(coverage, columns=["code", "first", "last", "bars"])
