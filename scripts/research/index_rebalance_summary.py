from pathlib import Path
import pandas as pd

out = Path("artifacts/research/index_rebalance")
df = pd.read_csv(out / "unique.csv", dtype={"code": str})
all_rows = pd.read_csv(out / "events.csv", dtype={"code": str})
metrics = "pre60 pre20 gap drift last day1 post5 post20 post60".split()
results = []


def append(kind, tag, g):
    for m in metrics:
        matched = g["match_" + m].dropna()
        results.append(dict(kind=kind, group=tag, window=m, events=len(g), n=g[m].count(),
                            mean=g[m].mean(), median=g[m].median() if g[m].count() else None,
                            up=g[m].dropna().gt(0).mean(),
                            excess=g["ex_" + m].mean(), matched_n=len(matched), matched=matched.mean(),
                            beat=matched.gt(0).mean(), activity_median=g.activity.median()))


append("period", "full", df)
append("period", "early", df[df.effective < "2025"])
append("period", "holdout", df[df.effective >= "2025"])
for kind, groups in [("batch", df.groupby("effective")), ("year", df.groupby(df.effective.str[:4])),
                     ("index", all_rows.groupby("index_name"))]:
    for tag, group in groups:
        append(kind, tag, group)
summary = pd.DataFrame(results)
summary.to_csv(out / "summary.csv", encoding="utf-8-sig", index=False, float_format="%.8f")
print(summary[summary.group == "full"].round(4).to_string(index=False))
print(summary.pivot(index=["kind","group"], columns="window", values="matched")
      [["pre60","drift","last","post20","post60"]].mul(100).round(2).to_string())
