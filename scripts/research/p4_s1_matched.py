"""复算旧 P4 的同期限退出增量，不用于选股或下单。"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from mytrading.backtest.price_limit import LIMIT_TOLERANCE, limit_threshold
from mytrading.market_data.schema import standardize_kline_df
from p4_s1_detector import add_s1_fields
from p4_s1_execution import Bar, HORIZON, Outcome, VARIANTS, simulate
from p4_s1_matched_report import report

ROOT = Path("artifacts/research")
SOURCE = ROOT / "p2_validation/events.csv"
INDEX = Path("data/index/sh000001.csv")
QUOTES = Path("data/kline/cn-equity/day/qfq")
CUTOFF = "2026-12-15"


def market_days():
    series = pd.read_csv(INDEX, usecols=["date"]).date
    return sorted(set(series[series.between("2022-01-01", CUTOFF)]))


def aligned(code, calendar):
    path = QUOTES / f"{code}.csv"
    frame = standardize_kline_df(pd.read_csv(path))
    frame = frame.loc[frame.date <= pd.Timestamp(CUTOFF).date()]
    values = frame[["open", "high", "low", "close", "volume"]]
    active = (values > 0).all(axis=1) & np.isfinite(values).all(axis=1)
    fields = add_s1_fields(frame[active])
    bars = [None] * len(calendar)
    trimmed = fields[fields.date >= pd.Timestamp("2022-01-01").date()]
    for day, *row in trimmed[["date", *Bar._fields]].itertuples(index=False, name=None):
        idx = calendar.get(day.isoformat())
        if idx is not None:
            bars[idx] = Bar(*row)
    return bars


def classify(event, days, calendar, last, bars, limit):
    i = calendar[event.signal_date]
    if event.entry_status != "filled":
        return event.entry_status, 0
    if i + 1 + HORIZON > last:
        return "window_cutoff", 0
    if event.entry_date != days[i + 1]:
        return "entry_mismatch", 0
    entry, prior = bars[i + 1], bars[i]
    if not entry or not prior:
        return "unavailable", 0
    if entry.open / prior.close - 1 >= limit:
        return "limit_up", 0
    qty = int(20000 / (entry.open * 1.001) / 100) * 100
    return ("eligible" if qty else "lot"), qty


def read_events(size):
    events = pd.read_csv(SOURCE, dtype=str, keep_default_na=False)
    if size:
        keys = events.loc[events.group == "signal", "pair_id"].head(size)
        events = events[events.pair_id.isin(keys)]
    return events


def run(events):
    days = market_days()
    calendar = {day: i for i, day in enumerate(days)}
    year_end = {day[:4]: i for day, i in calendar.items()}
    entries, trades = [], []
    for n, (code, group) in enumerate(events.groupby("code"), 1):
        bars = aligned(code, calendar)
        limit = limit_threshold(code) - LIMIT_TOLERANCE
        cache = {}
        for event in group.itertuples(index=False):
            key = (event.pair_id, code, event.signal_date, event.group, event.signal_date[:4])
            end = year_end[key[-1]]
            status, qty = classify(event, days, calendar, end, bars, limit)
            entries.append((*key, event.entry_date, status, qty))
            if status != "eligible":
                continue
            start = calendar[event.entry_date]
            if start not in cache:
                cache[start] = [simulate(bars, start, end, limit, qty, v) for v in VARIANTS]
            for variant, result in zip(VARIANTS, cache[start]):
                s1_date = days[start + result.s1_age] if result.s1_age >= 0 else ""
                trades.append((*key, variant, s1_date, *result))
        if n % 250 == 0:
            print(f"codes={n} events={len(entries)}", flush=True)
    cols = ["pair_id", "code", "signal_date", "group", "year"]
    inputs = pd.DataFrame(entries, columns=cols + ["entry_date", "status", "qty"])
    results = pd.DataFrame(trades, columns=cols + ["variant", "s1_date", *Outcome._fields])
    return inputs, results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--output", type=Path, default=ROOT / "p4_matched")
    args = p.parse_args()
    out = args.output / f"pilot_{args.limit}" if args.limit else args.output
    out.mkdir(parents=True, exist_ok=True)
    entries, trades = run(read_events(args.limit))
    entries.to_csv(out / "entries.csv", index=False, encoding="utf-8-sig")
    trades.to_csv(out / "trades.csv.gz", index=False, encoding="utf-8-sig",
                  compression={"method": "gzip", "compresslevel": 1, "mtime": 1})
    report(out, entries, trades)


if __name__ == "__main__":
    main()
