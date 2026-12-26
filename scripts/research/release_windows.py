import csv
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
DAILY = DATA / "model-release-daily"
CUTOFF = "2026-12-10"
MARKETS = {
    "CN": ("Asia/Shanghai", 15, "sh000300", ["002261", "000034", "002152"]),
    "HK": ("Asia/Hong_Kong", 16, "hk02800", ["hk00100", "hk02513"]),
    "US": ("America/New_York", 16, "usQQQ.OQ", [
        "usAMZN.OQ", "usMSFT.OQ", "usGOOGL.OQ", "usAVGO.OQ", "usNVDA.OQ",
    ]),
}
SPLITS = {
    "usAMZN.OQ": "2022-06-06",
    "usGOOGL.OQ": "2022-07-18",
    "usNVDA.OQ": "2024-06-10",
    "usAVGO.OQ": "2024-07-15",
}


def close_series(symbol):
    directory = DAILY
    if symbol == "sh000300":
        directory = DATA / "index"
    elif symbol.isdigit():
        directory = DATA / "kline/cn-equity/day/qfq"
    bars = pd.read_csv(directory / f"{symbol}.csv", index_col="date")
    if not (bars.index.is_unique and bars.index.is_monotonic_increasing):
        raise ValueError(f"Invalid daily series: {symbol}")
    bars = bars.loc[:CUTOFF]
    # Historical index rows have amount but no volume; their dates are still sessions.
    if symbol != "sh000300":
        bars = bars.loc[bars.volume > 0]
    return bars.close.where(bars.close > 0)


def spans(event, calendar, zone, closing):
    day = event["date"]
    after = event.get("evening_cn") and zone.startswith("Asia/")
    if event.get("utc"):
        local = pd.Timestamp(event["utc"]).tz_convert(zone)
        day, after = local.date().isoformat(), local.hour >= closing
    first = calendar.searchsorted(day, side="right" if after else "left")
    following = calendar.searchsorted(day, side="right")
    for anchor, length in ((first, 1), (following, 1), (following, 3), (following, 5),
                           (first, 5), (following, 10), (following, 20)):
        start, end = anchor - 1, anchor + length - 1
        yield (start, end) if start >= 0 and end < len(calendar) else None


def change(series, start, end):
    split = SPLITS.get(series.name)
    if split and series.index[start] < split <= series.index[end]:
        return None
    segment = series.iloc[start:end + 1]
    if segment.isna().any():
        return None
    return round(float(segment.iloc[-1] / segment.iloc[0] - 1) * 100, 5)


def valid_path(series, bounds):
    if not bounds:
        return []
    start, end = bounds
    path = []
    for date, price in series.iloc[start:end+1].items():
        if pd.isna(price) or (path and date == SPLITS.get(series.name)):
            break
        path.append(price)
    return path if len(path)>1 else []


def market_data(events, extra=()):
    prices, windows, paths, sessions = {}, {}, {}, {}
    for market, (zone, closing, benchmark, symbols) in MARKETS.items():
        base = close_series(benchmark)
        calendar = base.index
        if calendar[-1] != CUTOFF or base.isna().any():
            raise ValueError(f"Incomplete calendar: {benchmark}")
        dates = [list(spans(event, calendar, zone, closing)) for event in events]
        ranges = [(r[1][0], min(r[1][0]+20, len(base)-1)) if r[1] else None for r in dates]
        sessions[market] = [list(calendar[a[0]:a[1]+1]) if a else [] for a in ranges]
        windows[market] = [
            [[calendar[s[0]], calendar[s[1]], change(base, *s)] if s else None for s in row]
            for row in dates
        ]
        for symbol in ([s[0] for s in extra if s[2] == market] if extra else symbols):
            close = close_series(symbol).reindex(calendar).rename(symbol)
            prices[symbol] = [
                [change(close, *s) if s else None for s in row] for row in dates
            ]
            paths[symbol] = [valid_path(close, a) for a in ranges]
            for row, path in zip(prices[symbol], paths[symbol]):
                for k, n in ((1, 1), (2, 3), (3, 5), (5, 10), (6, 20)):
                    assert (row[k] is None) == (len(path) <= n)
                    if row[k] is not None:
                        assert abs((path[n]/path[0]-1)*100-row[k]) < .00001
    return prices, windows, paths, sessions


if __name__ == "__main__":
    folder = ROOT / "research/model-releases"
    events = json.loads((folder / "notices.json").read_text(encoding="utf8"))
    prices, windows, _, _ = market_data(events)
    positions = {(e["maker"], e["model"], e["date"]): i for i, e in enumerate(events)}
    with (folder / "daily-reactions.csv").open(encoding="utf-8-sig") as src:
        rows = [r for r in csv.DictReader(src) if r["scenario"] == "main"]
    for r in rows:
        idx = positions[r["maker"], r["model"], r["date"]]
        symbol = r["symbol"]
        market = "HK" if symbol.startswith("hk") else "US"
        assert windows[market][idx][0][1] == r["session"]
        for pos, horizon in ((0, 1), (4, 5)):
            stock = r[f"stock_{horizon}"]
            bench = r[f"bench_{horizon}"]
            w = windows[market][idx][pos]
            assert prices[symbol][idx][pos] == (float(stock) if stock else None), r
            assert (w[2] if w else None) == (float(bench) if bench else None), r
    print(f"Verified {len(rows)} main observations from {len(events)} notices.")
