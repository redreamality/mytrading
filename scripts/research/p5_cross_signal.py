from __future__ import annotations

import numpy as np
import pandas as pd

from p5_cross_index import asof_us, load_index
from p5_etf_daily import calendar_days, read_daily


def plans(bars: pd.DataFrame, us: pd.DataFrame) -> pd.DataFrame:
    aligned = asof_us(us, bars.index)
    prior = bars.shift(1)
    usable = (prior.close * prior.volume).rolling(20).median() >= 10_000_000
    # Historical ratios absorb slow changes in FX and the fund premium, not real-time NAV.
    scale = (bars.close / aligned.close).shift(1).rolling(20).median()
    fair = aligned.close * scale
    change = aligned.close / aligned.close.shift(1) - 1
    eligible = usable & aligned.date.ne(aligned.date.shift(1)) & scale.notna()
    df = pd.DataFrame(index=bars.index)
    df["us_date"] = aligned.date
    df["known_by"] = aligned.available
    df["eligible"] = eligible
    df["shock"] = change <= -.015
    df["prev"] = (prior.close * 1000).round()
    df["discount"] = np.floor(fair * 990)
    df["naive"] = np.floor(df.prev * .99)
    return df.loc["2020-01-01":]


def tests(bars: pd.DataFrame, us: pd.DataFrame, planned: pd.DataFrame) -> None:
    for cutoff in ("2024-01-02", "2024-03-11", "2024-10-08", "2024-11-04"):
        cut = bars.loc[:cutoff].copy()
        cut.iloc[-1] = np.nan
        fixed = plans(cut, us[us.date < cutoff])
        pd.testing.assert_frame_equal(fixed, planned.loc[:cutoff])
    assert planned.loc["2024-03-11", "known_by"].hour == 5
    assert planned.loc["2024-03-12", "known_by"].hour == 4
    assert planned.loc["2024-11-05", "known_by"].hour == 5


def execute(bars: pd.DataFrame, planned: pd.DataFrame, rule: str) -> pd.DataFrame:
    days = planned[planned.eligible].copy()
    ticks = (bars.loc[days.index] * 1000).round()
    days["rule"] = rule
    if rule in ("discount", "naive"):
        limit = days[rule]
        order = limit.between(.91 * days.prev, 1.09 * days.prev)
    else:
        limit = np.floor(1.09 * days.prev)
        order = days.shock if rule == "shock" else ~days.shock
    auction = order & (ticks.open < limit)
    later = order & ~auction & (ticks.low < limit)
    filled = auction | later
    # Keep all crossed orders, including adverse late entries, to avoid cherry-picking.
    cost = ticks.open.where(auction, limit)
    days["order"] = order
    days["fill"] = np.select([auction, later], ["open", "later"], default="none")
    days["touch_only"] = order & (ticks.low == limit)
    days["late_uncertain"] = later & (ticks.close < limit)
    days["exit_risk"] = filled & (ticks.close <= .905 * days.prev)
    days["gross_bp"] = (10_000 * (ticks.close / cost - 1)).where(filled)
    days["open_benchmark_bp"] = 10_000 * (ticks.close / ticks.open - 1)
    return days.drop(columns=["prev", "discount", "naive", "eligible"])


def research_frame() -> pd.DataFrame:
    bars, _ = read_daily("513500", calendar_days())
    us = load_index()
    planned = plans(bars, us)
    tests(bars, us, planned)
    rules = ["discount", "naive", "shock", "no_shock"]
    return pd.concat([execute(bars, planned, name) for name in rules])
