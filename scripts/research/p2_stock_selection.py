from pathlib import Path

import pandas as pd

from p2_stock_factors import START, annotate


OUT = Path("artifacts/research/p2_stock")
EVENTS = Path("artifacts/research/p2_validation/events.csv")
FILTERS = {"peer_alpha20": 0, "quality": 0, "frozen_yield": .04}


def matched_events(events):
    visible = events[events.signal_date >= START]
    controls = visible[visible.group == "control"]
    signals = visible[visible.group == "signal"].copy()
    if signals.empty or signals.pair_id.duplicated().any():
        raise ValueError("可见窗口须每个 pair_id 一行信号")
    if (visible.groupby("pair_id").signal_date.nunique() != 1).any():
        raise ValueError("对照与信号必须同日")
    if (visible.entry_date.notna() & (visible.entry_date.fillna("") <= visible.signal_date)).any():
        raise ValueError("入场日不能早于或等于信号日")
    for column in ("ret5", "ret10", "ret20"):
        baseline = controls.groupby("pair_id")[column].mean()
        signals[f"excess_{column}"] = signals[column] - signals.pair_id.map(baseline)
    return signals


def comparison(window, group, column):
    metric = f"excess_{column}"
    for feature, threshold in FILTERS.items():
        valid = group[group[feature].notna() & group[metric].notna()]
        passed = valid[feature] > threshold
        high = valid[passed]
        low = valid[~passed]
        dates = high.groupby("signal_date")[metric].mean() - low.groupby("signal_date")[metric].mean()
        yield dict(window=window, horizon=column, filter=feature, total=len(group),
                   visible=group[feature].notna().sum(), paired=len(valid), kept=len(high),
                   dropped=len(low), matched_dates=dates.count(), same_day_spread=dates.mean(),
                   kept_net=high[column].mean(), kept_excess=high[metric].mean(),
                   dropped_excess=low[metric].mean(), base_excess=valid[metric].mean(),
                   excess_lift=high[metric].mean() - valid[metric].mean())


def main():
    events = pd.read_csv(EVENTS, dtype={"code": str, "pair_id": str})
    factors = annotate(matched_events(events))
    rows = []
    for window, subset in [("all", factors), ("since_oct", factors[factors.signal_date >= "2026-10-01"])]:
        for column in ("ret5", "ret10", "ret20"):
            rows.extend(comparison(window, subset, column))
    OUT.mkdir(parents=True, exist_ok=True)
    factors.to_csv(OUT / "stock_events.csv", index=False, encoding="utf-8-sig")
    summary = pd.DataFrame(rows)
    summary.to_csv(OUT / "filters.csv", index=False, encoding="utf-8-sig")
    print(summary[summary.horizon == "ret10"].to_string(index=False))


if __name__ == "__main__":
    main()
