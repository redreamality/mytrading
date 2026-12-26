from __future__ import annotations

from hashlib import sha256

import pandas as pd
import requests

from p5_etf_daily import DATA, OUT as ETF_OUTPUT


OUT = ETF_OUTPUT.parent / "p5_cross"
INDEX = DATA / "us_INX.csv"


def get_year(year: int) -> list:
    endpoint = "https://web.ifzq.gtimg.cn/appstock/app/usfqkline/get"
    params = f"us.INX,day,{year}-01-01,{year}-12-31,300,qfq"
    response = requests.get(endpoint, params={"param": params}, timeout=10)
    response.raise_for_status()
    rows = response.json()["data"]["us.INX"]["day"]
    return [row[:3] for row in rows if row[0].startswith(str(year)) and row[0] <= "2026-12-14"]


def load_index() -> pd.DataFrame:
    cached = INDEX.is_file()
    if cached:
        frame = pd.read_csv(INDEX, encoding="utf-8-sig")
    else:
        rows = []
        for year in range(2019, 2027):
            rows.extend(get_year(year))
        frame = pd.DataFrame(rows, columns=["date", "open", "close"])
    frame.date = pd.to_datetime(frame.date)
    frame[["open", "close"]] = frame[["open", "close"]].astype(float)
    if not (frame.date.is_unique and frame.date.is_monotonic_increasing and
            frame.date.diff().max().days <= 5 and frame.date.dt.dayofweek.max() <= 4 and
            (frame[["open", "close"]] > 0).all().all() and frame.date.iloc[-1] == pd.Timestamp("2026-12-14")):
        raise ValueError(frame.groupby(frame.date.dt.year).date.agg(["min", "max", "size"]))
    if not cached:
        frame.to_csv(INDEX, index=False, encoding="utf-8-sig", mode="x")
    return frame


def asof_us(frame: pd.DataFrame, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    # A 16:00 ET cutoff also delays early closes conservatively.
    times = (frame.date + pd.Timedelta(hours=16)).dt.tz_localize("America/New_York")
    f = frame.assign(available=times.dt.tz_convert("Asia/Shanghai"))
    deadline = (calendar + pd.Timedelta(hours=9)).tz_localize("Asia/Shanghai")
    result = pd.merge_asof(pd.DataFrame({"deadline": deadline}), f, left_on="deadline", right_on="available")
    result.index = calendar
    assert (result.available < result.deadline).all()
    assert (result.date < calendar).all()
    return result


if __name__ == "__main__":
    index = load_index()
    audit = index.groupby(index.date.dt.year).date.agg(["min", "max", "size"])
    print(audit)
    print(sha256(INDEX.read_bytes()).hexdigest())
    OUT.mkdir(parents=True, exist_ok=True)
    audit.to_csv(OUT / "coverage.csv", encoding="utf-8-sig")
