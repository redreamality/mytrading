import pandas as pd

from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.schema import standardize_kline_df
from p2_signal_events import NAME, PATHS, ROOT

OUT = ROOT / "p2_validation"


def validate(events):
    pool = pd.read_csv(OUT / "pool.csv", dtype={"code": str})
    assert pool.code.nunique() == 2000 and pool.groupby("fold").size().eq(400).all()
    assert events.groupby("pair_id").signal_date.nunique().eq(1).all()
    assert not events.duplicated(["pair_id", "code"]).any()
    assert events.groupby(["code", "signal_date"]).group.nunique().eq(1).all()
    spec = load_strategies_config()[NAME].copy()
    spec.pop("red_layer_gate", None)
    strategy = create_strategy_from_definition(NAME, spec, paths=PATHS)
    samples = events.groupby(["year", "group"]).sample(n=12, random_state=1215)
    for row in samples.itertuples():
        path = PATHS.kline_day_dir / "qfq" / f"{row.code}.csv"
        df = standardize_kline_df(pd.read_csv(path))
        hist = df[df.date <= pd.Timestamp(row.signal_date).date()]
        assert bool(strategy.select_single(hist)) == (row.group == "signal"), row
    print("truncated checks", len(samples))


def main():
    events = pd.read_csv(OUT / "events.csv", dtype={"code": str})
    events["year"] = events.signal_date.str[:4]
    validate(events)
    signals = events[events.group == "signal"].set_index("pair_id")
    print(signals.entry_status.value_counts())
    rows = []
    for n in (5, 10, 20):
        name = f"ret{n}"
        control = events[events.group == "control"].groupby("pair_id")[name].mean()
        pairs = signals.join(control.rename("peer")).dropna(subset=[name, "peer"])
        for label, sub in [("all", pairs), *pairs.groupby("year"), *pairs.groupby("fold")]:
            daily = sub.groupby("signal_date")[[name, "peer"]].mean()
            rows.append(dict(window=n, sample=label, count=len(sub), days=len(daily),
                             net=daily[name].mean(), control=daily.peer.mean(),
                             excess=(daily[name] - daily.peer).mean()))
    frame = pd.DataFrame(rows)
    print(frame[(frame.window == 10) | (frame["sample"] == "all")].round(5).to_string(index=False))
    frame.to_csv(OUT / "summary.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
