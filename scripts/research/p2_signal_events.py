import argparse
from datetime import date
from pathlib import Path
from random import Random

import numpy as np
import pandas as pd

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.price_limit import LIMIT_TOLERANCE, limit_threshold
from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df

ROOT = Path("artifacts/research")
PATHS = MarketDataPaths(Path("data"))
NAME = "bbi_kdj_line_lifecycle"
COST = CostCalculator()


def outcome(bars, days, index, code):
    limit = limit_threshold(code) - LIMIT_TOLERANCE
    row = dict(entry_date=None, entry_status="cutoff", ret5=None, ret10=None, ret20=None)
    if index + 1 >= len(days) or days[index + 1].year != days[index].year:
        return row
    op, volume, prev = bars[index + 1]
    if not (np.isfinite([op, volume, prev]).all() and op > 0 and prev > 0 and volume > 0):
        row["entry_status"] = "missing_or_halted"
        return row
    if op / prev - 1 >= limit:
        row["entry_status"] = "limit_up"
        return row
    price = op * 1.001
    qty = int(20000 / price / 100) * 100
    if not qty:
        row["entry_status"] = "lot"
        return row
    row.update(entry_date=days[index + 1], entry_status="filled")
    basis = price * qty + COST.calculate_buy_cost(price * qty)
    for n in (5, 10, 20):
        j = index + 1 + n
        if j >= len(days) or days[j].year != days[index].year:
            continue
        op, volume, prev = bars[j]
        if not (np.isfinite([op, volume, prev]).all() and op > 0 and volume > 0 and prev > 0):
            continue
        if op / prev - 1 <= -limit:
            continue
        sold = op * .999 * qty
        row[f"ret{n}"] = (sold - COST.calculate_sell_cost(sold)) / basis - 1
    return row


def process(files, fold, days, strategy, coverage):
    bars, signals, eligible = {}, {}, {}
    for path in files:
        c = path.stem
        df = standardize_kline_df(pd.read_csv(path))
        df = df.loc[df.date <= days[-1]].reset_index(drop=True)
        coverage.append(dict(code=c, fold=fold, first=df.date.min(), last=df.date.max(), rows=len(df)))
        if len(df) <= 120 or df.date.iloc[-1] < days[0]:
            continue
        mask = (df.index >= 120) & (df.close > 0) & (df.volume > 0)
        eligible[c] = set(df.date[mask])
        signals[c] = set(strategy.precompute_signals({c: df}, days).get(c, [])) & eligible[c]
        aligned = df.set_index("date").reindex(days)
        bars[c] = np.column_stack([aligned.open, aligned.volume, aligned.close.shift()])
    rows = []
    for i, day in enumerate(days):
        picks = [c for c in bars if day in signals[c]]
        if not picks:
            continue
        pool = [c for c in bars if day in eligible[c] and c not in picks]
        for c in picks:
            key = f"{day}_{c}"
            peers = [p for p in pool if limit_threshold(c) == limit_threshold(p)]
            for code in [c] + Random(key).sample(peers, min(len(peers), 3)):
                rows.append(dict(code=code, pair_id=key, signal_date=day, fold=fold,
                                 group="signal" if code == c else "control",
                                 **outcome(bars[code], days, i, code)))
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=2000)
    size = p.parse_args().limit
    out = ROOT / ("p2_validation" if size == 2000 else f"p2_pilot_{size}")
    out.mkdir(parents=True, exist_ok=True)
    files = list((PATHS.kline_day_dir / "qfq").glob("*.csv"))
    excluded = set(pd.read_csv(ROOT / "p1_sample_20261215/pool.csv", dtype=str).code)
    excluded.update(p.stem for p in files[:200])
    sample = Random(12152026).sample(sorted(f for f in files if f.stem not in excluded), size)
    calendar = pd.read_csv(PATHS.index_path(code="sh000001"), parse_dates=["date"]).date.dt.date
    days = sorted({d for d in calendar if date(2022, 1, 1) <= d <= date(2026, 12, 15)})
    spec = load_strategies_config()[NAME].copy()
    spec.pop("red_layer_gate", None)
    strategy = create_strategy_from_definition(NAME, spec, paths=PATHS)
    coverage, events = [], []
    for start in range(0, size, 400):
        events.extend(process(sample[start:start + 400], start // 400 + 1, days, strategy, coverage))
        print(len(coverage), len(events), flush=True)
    pd.DataFrame(coverage).to_csv(out / "pool.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(events).to_csv(out / "events.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
