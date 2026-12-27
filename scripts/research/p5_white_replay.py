from __future__ import annotations

import numpy as np
import pandas as pd

from mytrading.indicators import compute_bbi, compute_zx_lines
from p5_orders import LIMIT_TOLERANCE, exit_order, limit_threshold, pnl
from p5_setups import DAY, END, ROOT


OUT = ROOT / "p5_white"
FIELDS = ["open", "high", "low", "close", "volume"]
RULES = ["close", "open", "below", "touch_line", "touch_low"]


def source(limit):
    cols = ["model", "code", "date", "planned_exit", "group", "rule", "qty", "entry",
            "net", "bbi_d", "d_close", "exit_date", "blocked"]
    parts = []
    for f in pd.read_csv(ROOT / "p5_overnight/trades.csv.gz", usecols=cols, dtype={"code": str},
                         chunksize=150000):
        parts.append(f[(f.group == "signal") & f.rule.isin(["close", "open", "below", "zx"])])
    data = pd.concat(parts)
    data["priority"] = np.select([data.model == "panic", data.model == "discount"], [0, 2], 1)
    key = ["code", "date"]
    data = data.sort_values(["priority", "model"]).drop_duplicates(key + ["rule"])
    close = data[data.rule == "close"]
    for strategy in ("open", "below", "zx"):
        expected = data[data.rule == strategy][key + ["net"]].rename(columns={"net": strategy})
        close = close.merge(expected, on=key, validate="1:1")
    if limit:
        close = close[close.code.isin(close.code.unique()[:limit])]
    return close


def touch_exits(matrix, d, end, bound, line, opening, closing):
    e = d + 1
    op, _, low, close, volume = matrix[e]
    if not np.isfinite(line):
        return "missing_line", (closing, closing)
    if not (op > 0 and volume > 0):
        return "suspended", (opening, opening)
    if low > line:
        return "untouched", (closing, closing)
    assert low > 0 and close > 0
    floor = matrix[d, 3] * (1 - bound)
    event = "open_below" if op < line else "at_line" if op == line else "cross"

    def place(price):
        if price <= floor:
            return exit_order(matrix, e, end, bound, "open")
        return e, price, "proxy"

    return event, (place(min(op, line)), place(low))


def replay_one(row, bars, lines, calendar, indicator):
    d = calendar.get_loc(row.date)
    e = d + 1
    end = calendar.searchsorted(str(int(row.date[:4]) + 1))
    limit = limit_threshold(row.code) - LIMIT_TOLERANCE
    op, _, _, close, _ = bars[d]
    line = lines[d]
    expected_line = row.bbi_d if indicator == "bbi" else line
    assert np.allclose([op, close, line], [row.entry, row.d_close, expected_line], equal_nan=True, rtol=1e-8), (
        row, op, close, line)
    assert calendar[e] == row.planned_exit and d < e < end
    opening = exit_order(bars, d, end, limit, "open")
    closing = exit_order(bars, d, end, limit, "close")
    event, proxies = touch_exits(bars, d, end, limit, line, opening, closing)
    below = close <= line
    values = [closing, opening, opening if below else closing, *proxies]
    position = "profit" if close > op else "loss" if close < op else "flat"
    base = dict(indicator=indicator, model=row.model, code=row.code, date=row.date, e=row.planned_exit,
                position=position, broken=below, event=event, day_bp=(close/op-1)*10000,
                distance_bp=(close/line-1)*10000, reset_gap=below and bars[e, 0] > line)
    for rule, (i, sell, _) in zip(RULES, values):
        paid, gain = pnl(row.qty, op, sell, 1)
        paid2, gain2 = pnl(row.qty, op, sell, 2)
        base[rule] = gain / paid
        base[rule + "_stress"] = gain2 / paid2
        base[rule + "_blocked"] = i - e
        base[rule + "_exit"] = calendar[i] if i < end else ""
    assert base["close_blocked"] == row.blocked
    assert np.allclose([base["close"], base["open"], base["below"]],
                       [row.net, row.open, row.below if indicator == "bbi" else row.zx],
                       equal_nan=True, rtol=1e-7, atol=1e-9)
    return base


def replay(limit=None):
    inputs = source(limit)
    dates = pd.Index(pd.read_csv("data/index/sh000001.csv").date)
    dates = dates[(dates >= "2019") & (dates <= END)]
    samples = []
    for n, (code, group) in enumerate(inputs.groupby("code")):
        frame = pd.read_csv(DAY / "qfq" / f"{code}.csv", index_col="date").reindex(dates)
        matrix = frame[FIELDS].to_numpy(float)
        for indicator, line in [("bbi", compute_bbi(frame)), ("zx", compute_zx_lines(frame)[0])]:
            lines = line.to_numpy()
            samples.extend(replay_one(row, matrix, lines, dates, indicator) for row in group.itertuples())
        if n % 500 == 499:
            print(n + 1, "stocks", flush=True)
    result = pd.DataFrame(samples)
    assert not result.duplicated(["indicator", "code", "date"]).any()
    return result


if __name__ == "__main__":
    import argparse
    from p5_overnight import write
    cli = argparse.ArgumentParser()
    cli.add_argument("--limit", type=int)
    args = cli.parse_args()
    output = replay(args.limit)
    print(output.groupby(["position", "broken", "event"]).size())
    if not args.limit:
        OUT.mkdir(parents=True, exist_ok=True)
        write(output, OUT / "paths.csv.gz")
