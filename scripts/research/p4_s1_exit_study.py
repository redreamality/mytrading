"""旧 P4 的 10 日与 20 日退出对照。S1 单独贡献请运行 p4_s1_matched.py。"""
from __future__ import annotations

import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.price_limit import LIMIT_TOLERANCE, limit_threshold
from mytrading.market_data.schema import standardize_kline_df
from p4_s1_detector import add_s1_fields
from p4_s1_reporting import compare_variants, summarize, write_readme

ROOT = Path("artifacts/research")
HORIZON = 20
VARIANTS = ("fixed10", "s1_full", "s1_half_s2")
COST = CostCalculator()


@lru_cache(maxsize=4096)
def load_frame(code: str) -> pd.DataFrame:
    path = Path("data/kline/cn-equity/day/qfq") / f"{code}.csv"
    return add_s1_fields(standardize_kline_df(pd.read_csv(path)))


def main() -> int:
    args = parse_args()
    events = pd.read_csv(ROOT / "p2_validation/events.csv", dtype={"code": str})
    events = events[(events.group == "signal") & (events.entry_status == "filled")]
    events = events.drop_duplicates("pair_id").reset_index(drop=True)
    if args.limit:
        events = events.head(args.limit)
    rows = []
    for n, event in enumerate(events.itertuples(index=False), 1):
        rows.extend(run_event(event))
        if n % 1000 == 0:
            print(f"processed={n}", flush=True)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    trades = pd.DataFrame(rows)
    trades.to_csv(out / "trades.csv", index=False, encoding="utf-8-sig")
    summary = summarize(trades)
    summary.to_csv(out / "summary.csv", index=False, encoding="utf-8-sig")
    comparison = compare_variants(trades)
    comparison.to_csv(out / "comparison.csv", index=False, encoding="utf-8-sig")
    write_readme(out, len(events), trades)
    return 0


def run_event(event) -> list[dict]:
    frame = load_frame(str(event.code).zfill(6))
    dates = pd.to_datetime(frame["date"]).dt.date.tolist()
    entry = pd.Timestamp(event.entry_date).date()
    if entry not in dates:
        return []
    start = dates.index(entry)
    if start + HORIZON >= len(frame):
        return []
    entry_bar = frame.iloc[start]
    prev = frame.iloc[start - 1] if start else entry_bar
    if _blocked_buy(str(event.code), float(entry_bar.open), float(prev.close)):
        return []
    rows = []
    for variant in VARIANTS:
        result = simulate(frame, start, str(event.code), variant)
        if result is not None:
            rows.append({"code": str(event.code).zfill(6), "signal_date": event.signal_date,
                         "entry_date": event.entry_date, "year": str(event.signal_date)[:4],
                         "variant": variant, **result})
    return rows


def simulate(frame: pd.DataFrame, start: int, code: str, variant: str) -> dict | None:
    entry = frame.iloc[start]
    buy = float(entry.open) * 1.001
    qty = int(20000 / buy / 100) * 100
    if qty <= 0:
        return None
    basis = qty * buy + COST.calculate_buy_cost(qty * buy)
    shares, proceeds, blocked = qty, 0.0, 0
    s1_seen, rebound, s1_high = False, False, None
    pending_ratio, pending_reason = None, ""
    reason, exit_age = "time", HORIZON
    for age in range(1, HORIZON):
        current = frame.iloc[start + age - 1]
        following = frame.iloc[start + age]
        if pending_ratio is not None and shares:
            prior_close = frame.iloc[start + age - 2].close if age > 1 else entry.close
            if _blocked_sell(code, float(current.open), float(prior_close)):
                blocked += 1
            else:
                sold = _shares_for_ratio(shares, pending_ratio)
                amount = sold * float(current.open) * 0.999
                proceeds += amount - COST.calculate_sell_cost(amount)
                shares -= sold
                reason = pending_reason or reason
                exit_age, pending_ratio = age, None
                pending_reason = ""
                if shares == 0:
                    break
        trigger = _stop_trigger(entry, current)
        reason = "stop" if trigger else "time"
        s1 = bool(current.s1)
        had_s1 = s1_seen
        if variant == "fixed10" and age >= 10:
            trigger, reason = True, "fixed10"
        elif not trigger and variant == "s1_full" and s1:
            trigger, reason = True, "s1_full"
        elif not trigger and variant == "s1_half_s2":
            if s1 and not had_s1:
                trigger, reason = True, "s1_half"
                s1_high = float(current.high)
            elif had_s1 and rebound and s1 and s1_high is not None and float(current.high) < s1_high * .99:
                trigger, reason = True, "s2_full"
            if s1_seen and age > 1 and float(current.close) > float(frame.iloc[start + age - 2].close):
                rebound = True
        s1_seen = had_s1 or s1
        if not trigger or shares <= 0:
            continue
        ratio = 0.5 if reason == "s1_half" else 1.0
        if _blocked_sell(code, float(following.open), float(current.close)):
            blocked += 1
            pending_ratio, pending_reason = ratio, reason
            continue
        sold = _shares_for_ratio(shares, ratio)
        amount = sold * float(following.open) * 0.999
        proceeds += amount - COST.calculate_sell_cost(amount)
        shares -= sold
        exit_age = age
        if shares == 0:
            break
    if shares:
        following = frame.iloc[start + HORIZON]
        if not _blocked_sell(code, float(following.open), float(frame.iloc[start + HORIZON - 1].close)):
            sold = shares
            amount = sold * float(following.open) * 0.999
            proceeds += amount - COST.calculate_sell_cost(amount)
            shares -= sold
            exit_age = HORIZON
    if shares:
        return {"status": "blocked", "net_return": np.nan, "exit_age": exit_age,
                "blocked": blocked + 1, "s1_seen": s1_seen, "reason": reason}
    return {"status": "filled", "net_return": proceeds / basis - 1,
            "exit_age": exit_age, "blocked": blocked, "s1_seen": s1_seen, "reason": reason}


def _stop_trigger(entry, current) -> bool:
    return float(current.low) < float(entry.low) - 0.05


def _shares_for_ratio(shares: int, ratio: float) -> int:
    if ratio >= 1:
        return shares
    return max(100, min(shares, int(shares * ratio / 100) * 100))


def _blocked_buy(code: str, open_: float, previous_close: float) -> bool:
    return open_ / previous_close - 1 >= limit_threshold(code) - LIMIT_TOLERANCE


def _blocked_sell(code: str, open_: float, previous_close: float) -> bool:
    return open_ / previous_close - 1 <= -(limit_threshold(code) - LIMIT_TOLERANCE)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--output", default="artifacts/research/p4_s1")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
