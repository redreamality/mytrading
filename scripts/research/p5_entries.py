import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import lru_cache
from pathlib import Path
from random import Random
from time import perf_counter

import pandas as pd

from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df


ROOT = Path("artifacts/research")
PATHS = MarketDataPaths(Path("data"))
MODELS = {"double30": "zhixing_b2_eager_double30", "bullish": "big_bullish"}
END = date(2026, 12, 15)


@lru_cache(maxsize=1)
def calendar():
    index = pd.read_csv(PATHS.index_path(code="sh000001"), parse_dates=["date"])
    return sorted({d for d in index.date.dt.date if date(2022, 1, 1) <= d <= END})


@lru_cache(maxsize=2)
def strategy(name):
    return create_strategy_from_definition(name, load_strategies_config()[name], paths=PATHS)


def process(item):
    code, fold = item
    raw = standardize_kline_df(pd.read_csv(PATHS.kline_day_dir / "qfq" / f"{code}.csv"))
    frame = raw.loc[raw.date <= END].reset_index(drop=True)
    if frame.date.duplicated().any() or not frame.date.is_monotonic_increasing:
        raise ValueError(f"invalid dates for {code}")
    mask = (frame.index >= 120) & (frame.close > 0) & (frame.volume > 0)
    eligible = sorted(set(frame.date[mask]).intersection(calendar()))
    coverage = dict(code=code, fold=fold, first=frame.date.min(), last=frame.date.max(),
                    rows=len(frame), eligible=len(eligible))
    signals, audits = [], []
    for model, name in MODELS.items():
        if not eligible:
            coverage[model] = 0
            continue
        algo = strategy(name)
        hits = sorted(algo.precompute_signals({code: frame}, eligible).get(code, []))
        if len(hits) != len(set(hits)) or set(hits).difference(eligible):
            raise ValueError(f"unexpected signals for {code}/{model}")
        coverage[model] = len(hits)
        signals.extend((model, code, day) for day in hits)
        rng = Random(f"1216:{code}:{model}")
        misses = sorted(set(eligible).difference(hits))
        for group in (hits, misses):
            if not group:
                continue
            day = rng.choice(group)
            single = bool(algo.select_single(frame.loc[frame.date <= day]))
            audits.append((model, code, day, day in hits, single))
    return coverage, signals, audits


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=2000)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    pool = pd.read_csv(ROOT / "p2_validation/pool.csv", dtype={"code": str})
    if len(pool) != 2000 or pool.code.nunique() != 2000 or not 0 < args.limit <= len(pool):
        parser.error("require 2000 unique P2 stocks and 1 <= limit <= 2000")
    if calendar()[-1] != END:
        raise ValueError("incomplete calendar")
    out = ROOT / "p5_entries"
    if args.limit < len(pool):
        out /= f"pilot{args.limit}"
    out.mkdir(exist_ok=True, parents=True)
    started = perf_counter()
    coverage, signals, audits = [], [], []
    items = pool.head(args.limit)[["code", "fold"]].itertuples(index=False, name=None)
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for stock, events, checks in executor.map(process, items, chunksize=8):
            coverage.append(stock)
            signals.extend(events)
            audits.extend(checks)
            if len(coverage) % 200 == 0:
                print(len(coverage), len(signals), round(perf_counter() - started, 1), flush=True)
    keys = ["model", "code", "signal_date"]
    events = pd.DataFrame(signals, columns=keys).sort_values(keys)
    audit = pd.DataFrame(audits, columns=keys + ["precompute", "single"])
    audit.to_csv(out / "audit.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(coverage).to_csv(out / "coverage.csv", index=False, encoding="utf-8-sig")
    if (audit.precompute != audit.single).any():
        raise ValueError(f"precompute mismatch; see {out / 'audit.csv'}")
    events.to_csv(out / "signals.csv", index=False, encoding="utf-8-sig")
    print(len(calendar()), len(audit), round(perf_counter() - started, 1))
    print(events.groupby("model").agg({"signal_date": ["count", "nunique"], "code": "nunique"}))


if __name__ == "__main__":
    main()
