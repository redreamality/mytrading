from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/kline/p5_etf"
OUT = ROOT / "artifacts/research/p5_etf"
CODES = ("510900", "513030", "513100", "513500", "518880")
BEGIN, END = "2019-11-01", "2026-12-15"
COLS = ["date", "open", "close", "high", "low", "volume"]


def fetch(code: str) -> pd.DataFrame:
    endpoint = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
    query = dict(symbol="sh" + code, scale=240, ma="no", datalen=2500)
    response = requests.get(endpoint, params=query, timeout=12)
    response.raise_for_status()
    bars = pd.DataFrame(response.json()).rename(columns={"day": "date"})
    return bars.loc[bars.date.between(BEGIN, END), COLS]


def read_daily(code: str, calendar: pd.DatetimeIndex) -> tuple[pd.DataFrame, dict]:
    path = DATA / f"{code}.csv"
    cached = path.is_file()
    raw = pd.read_csv(path, dtype=str, encoding="utf-8-sig") if cached else fetch(code)
    frame = raw.set_index("date").astype(float)
    frame.index = pd.to_datetime(frame.index)
    if not (frame.index.is_unique and frame.index.is_monotonic_increasing
            and frame.index.isin(calendar).all() and len(frame) >= .98 * len(calendar)
            and frame.index[0] == calendar[0] and frame.index[-1] == calendar[-1]):
        raise ValueError(f"{code}: check date range {frame.index[[0, -1]]} and {len(frame)} rows")
    prices = frame[["open", "close"]]
    if not ((frame > 0).all().all() and (prices.max(axis=1) <= frame.high).all()
            and (prices.min(axis=1) >= frame.low).all()):
        raise ValueError(f"{code}: bad OHLC or nonpositive volume")
    if not cached:
        DATA.mkdir(parents=True, exist_ok=True)
        raw.to_csv(path, index=False, encoding="utf-8-sig", mode="x")
    coverage = dict(code=code, rows=len(frame), calendar=len(calendar),
                    start=frame.index[0].date(), end=frame.index[-1].date(),
                    absent="|".join(calendar.difference(frame.index).strftime("%Y-%m-%d")),
                    sha256=sha256(path.read_bytes()).hexdigest())
    return frame.reindex(calendar), coverage


def calendar_days() -> pd.DatetimeIndex:
    index = pd.read_csv(ROOT / "data/index/sh000001.csv", parse_dates=["date"], index_col="date")
    calendar = index.loc[BEGIN:END].index
    if not (calendar.is_unique and calendar.is_monotonic_increasing and calendar[-1] == pd.Timestamp(END)):
        raise ValueError("Check SSE calendar")
    return calendar


if __name__ == "__main__":
    days = calendar_days()
    counts = []
    for symbol in CODES:
        _, audit = read_daily(symbol, days)
        counts.append(audit)
        print(audit, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(counts).to_csv(OUT / "coverage.csv", index=False, encoding="utf-8-sig")
