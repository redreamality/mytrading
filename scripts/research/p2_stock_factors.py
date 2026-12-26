from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
from random import Random

import numpy as np
import pandas as pd


START = "2026-06-01"
FROZEN = "2026-05-30"
SECTOR = Path("research/rq2/cache/sector_index.json")
QUARTERS = ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31"]


def cache_date(path):
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat()


@lru_cache(None)
def financials(code):
    path = Path("data/financial_quarterly/cn-equity") / f"{code}.csv"
    if not path.is_file() or cache_date(path) >= FROZEN:
        return np.nan, np.nan
    pnl = pd.read_csv(path).set_index("report_period")
    if not pnl.index.is_unique or QUARTERS[-1] not in pnl.index:
        return np.nan, np.nan
    fixed = pnl.reindex(QUARTERS)
    profit = fixed.loc[QUARTERS[-1], "deduct_non_recurring_net_profit"]
    growth = fixed.loc[QUARTERS[-1], "deduct_nrnp_yoy"]
    if pd.isna(profit) or pd.isna(growth):
        quality = np.nan
    else:
        quality = int(profit > 0 and growth > 0)
    return quality, fixed.net_profit.sum(min_count=4)


@lru_cache(16)
def cap_map(path):
    frame = pd.read_csv(path, dtype={"code": str})
    return frame.drop_duplicates("code", keep=False).set_index("code").mktcap


def market_caps():
    files = Path("data/snapshots/cn-equity/mktcap").glob("mktcap_????????.csv")
    return sorted((pd.Timestamp(f.stem[-8:]).date().isoformat(), cache_date(f), f) for f in files)


def lagged_cap(files, day, code):
    for snapshot, fetched, path in reversed(files):
        if max(snapshot, fetched) >= day:
            continue
        if (pd.Timestamp(day) - pd.Timestamp(snapshot)).days > 10:
            break
        cap = cap_map(path).get(code)
        if pd.notna(cap) and cap > 0:
            return snapshot, cap
    return None, np.nan


def momentum(path, calendar, *, require_volume=True):
    bars = pd.read_csv(path, usecols=["date", "close", "volume"])
    if require_volume:
        bars = bars.loc[bars.volume > 0]
    close = bars.drop_duplicates("date", keep=False).set_index("date").close
    series = close.where(close > 0).reindex(calendar)
    return series / series.shift(20) - 1


class SectorStrength:
    def __init__(self):
        if cache_date(SECTOR) >= FROZEN:
            raise ValueError("需要 2026-05-30 前冻结的行业快照")
        self.mapping = json.loads(SECTOR.read_text(encoding="utf-8"))
        members = defaultdict(list)
        for code, group in self.mapping.items():
            members[group].append(code)
        self.sample = {g: Random(g).sample(sorted(m), min(21, len(m))) for g, m in members.items()}
        index = Path("data/index/sh000001.csv")
        dates = pd.read_csv(index, usecols=["date"]).date
        self.calendar = sorted(set(dates[dates >= "2026-04-01"]))
        self.benchmark = momentum(index, self.calendar, require_volume=False)

    @lru_cache(None)
    def group_prices(self, sector):
        paths = [Path("data/kline/cn-equity/day/qfq") / f"{c}.csv" for c in self.sample.get(sector, [])]
        return pd.DataFrame({p.stem: momentum(p, self.calendar) for p in paths if p.is_file()},
                            index=self.calendar)

    def measure(self, code, day):
        sector = self.mapping.get(code)
        group = self.group_prices(sector)
        peers = group.loc[day].drop(code, errors="ignore").iloc[:20].dropna()
        alpha = peers.median() - self.benchmark.loc[day] if len(peers) >= 5 else np.nan
        return sector, len(peers), alpha


def annotate(signals):
    strength = SectorStrength()
    snapshots = market_caps()
    rows = []
    for ev in signals.sort_values("signal_date").itertuples():
        day, code = ev.signal_date, ev.code
        if day < START:
            raise ValueError("行业及财报快照尚不可见")
        sector, n, alpha = strength.measure(code, day)
        quality, profit = financials(code)
        snap, cap = lagged_cap(snapshots, day, code)
        rows.append(dict(pair_id=ev.pair_id, industry=sector, peer_count=n, peer_alpha20=alpha,
                         quality=quality, cap_date=snap, frozen_yield=profit / cap))
    return signals.merge(pd.DataFrame(rows), on="pair_id", validate="one_to_one")
