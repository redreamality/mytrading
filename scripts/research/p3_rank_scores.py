import argparse
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df
from p3_rank_fast import ranker

ROOT = Path("artifacts/research/p3_rank")
EVENTS = ROOT.parent / "p2_validation" / "events.csv"
NAME = "bbi_kdj_line_lifecycle"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    limit = args.limit
    paths = MarketDataPaths(Path("data"))
    config = load_strategies_config()[NAME].copy()
    config.pop("red_layer_gate", None)
    strategy = create_strategy_from_definition(NAME, config, paths=paths)
    events = pd.read_csv(EVENTS, dtype={"code": str}, usecols=["group", "pair_id", "signal_date", "code"])
    signals = events[events.group == "signal"]
    if limit:
        signals = signals.head(limit)
    print(f"{len(signals)} events; {signals.code.nunique()} codes", flush=True)
    started = perf_counter()
    rows = []
    for code, group in signals.groupby("code"):
        bars = standardize_kline_df(pd.read_csv(paths.kline_day_dir / "qfq" / f"{code}.csv"))
        vols = bars.close.pct_change(fill_method=None).rolling(20).std()
        offsets = {day.isoformat(): i for i, day in enumerate(bars.date)}
        calculate = ranker(bars) if args.quick else None
        for event in group.itertuples():
            i = offsets[event.signal_date]
            hist = bars.iloc[:i + 1]
            assert hist.date.max().isoformat() == event.signal_date
            score = calculate(i) if calculate else float(strategy.get_signal_score(hist))
            if calculate and (limit or len(rows) % 211 == 0):
                np.testing.assert_allclose(score, strategy.get_signal_score(hist), rtol=1e-9)
            rows.append(dict(pair_id=event.pair_id, score=score, low_vol20=-vols.iloc[i]))
            if len(rows) % 1000 == 0:
                print(len(rows), round(perf_counter() - started, 1), flush=True)
    result = pd.DataFrame(rows)
    assert result.pair_id.is_unique and set(result.pair_id) == set(signals.pair_id)
    assert np.isfinite(result[["score", "low_vol20"]]).all().all()
    out = ROOT / ("pilot" if limit else "")
    out.mkdir(parents=True, exist_ok=True)
    result.to_csv(out / ("quick.csv" if args.quick else "scores.csv"), encoding="utf-8-sig", index=False)
    print(f"seconds={perf_counter() - started:.2f}")


if __name__ == "__main__":
    main()
