from hashlib import sha256
from pathlib import Path

import pandas as pd

from p5_etf_daily import fetch
from p5_overnight import write
from p6_regime import OUT

ETF = Path("data/kline/p6_etf")
FUNDS = ("510300", "510500", "512100")


def bars(code, days):
    path = ETF / f"{code}.csv"
    f = pd.read_csv(path, dtype=str) if path.exists() else fetch(code)
    q = f.set_index("date").astype(float)
    assert q.index.is_unique and q.index.is_monotonic_increasing
    assert q.index.isin(days).all() and len(q) > .98 * len(days)
    assert q.index[0] == days[0] and q.index[-1] == days[-1]
    assert (q.low <= q[["open", "close"]].min(axis=1)).all()
    assert (q.high >= q[["open", "close"]].max(axis=1)).all() and (q > 0).all().all()
    if not path.exists():
        f.to_csv(path, index=False, encoding="utf-8-sig", mode="x")
    return dict(code=code, days=len(q), start=q.index[0], end=q.index[-1],
                missing="|".join(days.difference(q.index)), digest=sha256(path.read_bytes()).hexdigest(),
                large_gap=(q.open/q.close.shift()-1).abs().gt(.105).sum())


if __name__ == "__main__":
    ETF.mkdir(parents=True, exist_ok=True)
    calendar = pd.Index(pd.read_csv("data/index/sh000001.csv").date)
    days = calendar[(calendar >= "2019-11-01") & (calendar <= "2026-12-15")]
    records = pd.DataFrame([bars(code, days) for code in FUNDS])
    write(records, OUT/"etf_coverage.csv")
    print(records.drop(columns=["digest"]))
