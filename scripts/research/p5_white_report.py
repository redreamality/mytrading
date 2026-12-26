import numpy as np
import pandas as pd

from p5_overnight import write
from p5_white_replay import OUT, RULES


def scenarios(g):
    yield "all", g
    yield from g.groupby("event")
    for pos, broken in g[g.event != "missing_line"].groupby(["position", "broken"]):
        label = pos[0] + ("_below" if pos[1] else "_above")
        yield label, broken
        yield label + "_cross", broken[broken.event == "cross"]


def aggregate(sample, label, rule):
    use = sample.event.eq("cross") if label == "all" or label.endswith(("_below", "_above")) else True
    if rule.startswith("touch") and not isinstance(use, bool) and label != "open_below":
        actual = sample[rule].where(use, sample.close)
        blocked = sample[rule + "_blocked"].where(use, sample.close_blocked)
        stress = sample[rule + "_stress"].where(use, sample.close_stress)
    else:
        actual, blocked, stress = sample[rule], sample[rule + "_blocked"], sample[rule + "_stress"]
    x = actual.dropna().to_numpy() * 10000
    gains, losses = x[x > 0], x[x < 0]
    return dict(state=label, rule=rule, n=len(actual), filled=len(x), blocked=int((blocked > 0).sum()),
                mean_bp=x.mean() if x.size else np.nan,
                delta_bp=(actual - sample.close).mean()*10000,
                stress_bp=stress.mean()*10000, win_pct=(x > 0).mean()*100 if x.size else np.nan,
                payoff=-gains.mean()/losses.mean() if gains.size and losses.size else np.nan,
                tail_bp=np.sort(x)[:int(np.ceil(.05*len(x)))].mean() if x.size else np.nan)


def main():
    paths = pd.read_csv(OUT / "paths.csv.gz", dtype={"code": str})
    outputs = []
    for indicator, data in paths.groupby("indicator"):
        for pool, selected in (("all", data), ("panic", data[data.model == "panic"])):
            for period, chunk in [("dev", selected[selected.date < "2025"]),
                                  ("review", selected[selected.date >= "2025"]),
                                  ("2025", selected[selected.date.str.startswith("2025")]),
                                  ("2026", selected[selected.date.str.startswith("2026")])]:
                for label, sample in scenarios(chunk):
                    if sample.empty:
                        continue
                    for rule in RULES:
                        outputs.append(dict(indicator=indicator, pool=pool, period=period,
                                            **aggregate(sample, label, rule)))
    table = pd.DataFrame(outputs).round(4)
    write(table[table.state == "all"], OUT / "summary.csv")
    write(table[table.state != "all"], OUT / "states.csv")
    show = table[(table.period == "review") & (table.state.isin(["cross", "all"])) &
                 table.rule.isin(["close", "touch_line", "touch_low"])]
    print(show.to_string(index=False))
    paths["increment_bp"] = (paths.touch_line - paths.close) * 10000
    cross = paths[(paths.date >= "2025") & (paths.event == "cross")].sort_values("increment_bp")
    picks = cross.groupby(["indicator", "model"]).nth([0, -1])
    write(picks, OUT / "examples.csv")


if __name__ == "__main__":
    main()
