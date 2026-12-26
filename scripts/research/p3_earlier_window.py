import argparse
from random import Random

import numpy as np
import pandas as pd

from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.active_market_regime import build_active_market_regime_states
from mytrading.market_data.schema import standardize_kline_df
from p2_market_groups import read_prices
from p2_signal_events import NAME, PATHS, ROOT, process
from p3_allocation import read_bars, sequences
from p3_capital_book import simulate
from p3_rank_fast import ranker


def study(size):
    out = ROOT / ("p3_earlier" if size == 800 else "p3_earlier_pilot")
    out.mkdir(parents=True, exist_ok=True)
    files = list((PATHS.kline_day_dir / "qfq").glob("*.csv"))
    exclude = {p.stem for p in files[:200]}
    for folder in ("p1_sample_20261215", "p2_validation"):
        exclude.update(pd.read_csv(ROOT / folder / "pool.csv", dtype=str).code)
    sample = Random(16122026).sample(sorted(p for p in files if p.stem not in exclude), size)
    calendar = read_prices("data/index/sh000001.csv").set_index("date").index
    amv = build_active_market_regime_states(read_prices("data/active_market_value/0amv_daily.csv"))
    states = pd.Series({pd.Timestamp(a.date): a.regime for a in amv}).reindex(calendar).shift(1)
    states = states.loc["2020":"2021"]
    assert states.isin(["bear", "bull"]).all()
    dates = list(states.index.date)
    spec = load_strategies_config()[NAME].copy()
    spec.pop("red_layer_gate", None)
    strategy = create_strategy_from_definition(NAME, spec, paths=PATHS)
    rows, pool = [], []
    for i in range(0, size, 400):
        fold = 1 + i // 400
        events = pd.DataFrame(process(sample[i:i+400], fold, dates, strategy, pool))
        frame = events.query("group == 'signal'")[["code", "signal_date", "pair_id"]].copy()
        peers = events.query("group == 'control'").drop_duplicates("pair_id").set_index("pair_id")
        frame["peer"] = frame.pair_id.map(peers.code)
        frame["session"] = frame.signal_date.map({d: t for t, d in enumerate(dates)})
        for code, group in frame.groupby("code"):
            path = PATHS.kline_day_dir / "qfq" / f"{code}.csv"
            df = standardize_kline_df(pd.read_csv(path))
            df = df.loc[df.date <= dates[-1]]
            offsets = {d: t for t, d in enumerate(df.date)}
            score = ranker(df)
            vol = df.close.pct_change(fill_method=None).rolling(20).std()
            for key, day in group.signal_date.items():
                j = offsets[day]
                frame.loc[key, ["score", "low_vol20"]] = [score(j), -vol.iloc[j]]
                if key % 313 == 0:
                    np.testing.assert_allclose(score(j), strategy.get_signal_score(df.iloc[:j+1]), rtol=1e-9)
        assert np.isfinite(frame[["score", "low_vol20"]]).all().all()
        bars = {c: read_bars(c, states.index) for c in set(frame.code) | set(frame.peer.dropna())}
        for year in [2020, 2021]:
            days = np.flatnonzero(states.index.year == year).tolist()
            picks = sequences(frame, "score", "code")
            for label, mode, orders in [
                ("base", "base", picks), ("half", "half", picks), ("pause", "pause", picks),
                ("flatten", "flatten", picks), ("pause_ten", "pause_ten", picks),
                ("pause_low_vol20", "pause", sequences(frame, "low_vol20", "code")),
                ("pause_peer", "pause", sequences(frame, "score", "peer"))]:
                for scale in (1, 2):
                    metrics, _, _ = simulate(days, bars, orders, states.eq("bear").to_numpy(), mode, scale)
                    rows.append(dict(year=year, fold=fold, mode=label, cost=scale, **metrics))
        print("fold", fold, "signals", len(frame), flush=True)
    assert not exclude.intersection(p["code"] for p in pool)
    result = pd.DataFrame(rows)
    pd.DataFrame(pool).to_csv(out / "pool.csv", encoding="utf-8-sig", index=False)
    result.to_csv(out / "runs.csv", encoding="utf-8-sig", index=False)
    print(result.groupby(["mode", "cost"])[["ret", "drawdown", "exposure", "stale_value"]].mean().round(4))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=800)
    study(parser.parse_args().limit)
