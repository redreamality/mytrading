from pathlib import Path
import pandas as pd

OUT = Path("artifacts/research/index_rebalance")
df = pd.read_csv(OUT / "profiles.csv", dtype={"code": str})
df = df.dropna(subset=["drift"])
external = df.route.eq("外部")
internal = df.route.isin(["升档", "降档"])
df["win"] = df.drift.gt(0)
ref = df[internal].groupby(["effective", "to_index"])[["drift", "win"]].mean()
df = df.join(ref.add_prefix("internal_"), on=["effective", "to_index"])
df["vs_transfer"] = df.drift - df.internal_drift
df["win_diff"] = df.win - df.internal_win
df["vs_match"] = df.match_drift.where(df.match_drift.isna(), df.match_drift.gt(0))
df.loc[external].to_csv(OUT / "outside_cases.csv", index=False, encoding="utf-8-sig")
rules = {
    "全部": df.drift.notna(),
    "同日多指数": df.multi,
    "单指数": ~df.multi,
    "外部": external,
    "内部转入": internal,
    "外部剔除近涨停高开": external & df.gap.lt(.098),
    "升档": df.route.eq("升档"),
    "降档": df.route.eq("降档"),
    "前5日跌3%以上": df.pre5.le(-.03),
    "前60日跌15%以上": df.pre60.le(-.15),
    "前20日涨10%以上": df.pre20.ge(.10),
    "高波动": df.sigma.ge(.034),
    "成交规模前10%": df.activity.ge(.9),
    "近5日放量": df.volume_ratio.ge(1),
    "多指数且外部": df.multi & external,
    "外部且前5日下跌": external & df.pre5.lt(0),
    "多指数且前5日下跌": df.multi & df.pre5.lt(0),
}
for (src, dst), g in df.groupby(["from_index", "to_index"]):
    rules[f"{src}到{dst}"] = df.index.isin(g.index)


def stats(x):
    y = x.drift
    return dict(n=len(x), win=y.gt(0).mean(), avg=y.mean(), median=y.median(),
                lose5=y.lt(-.05).mean(), q10=y.quantile(.1), peer=x.peer_diff.mean(),
                beat=x.peer_diff.gt(0).mean(), match=x.match_drift.mean(),
                adverse5=x.worst_close.lt(-.05).mean(), cost_win=y.gt(.003).mean(),
                late_win=x.late.dropna().gt(0).mean(), late_avg=x.late.mean(),
                after20=x.post20.mean(), after20_n=x.post20.count(),
                vs_transfer=x.vs_transfer.mean(), win_diff=x.win_diff.mean(),
                match_win=x.vs_match.mean(), wins=y.gt(0).sum())


results = []
for name, mask in rules.items():
    sub = df[mask]
    for key, grp in [("总计", sub), *sub.groupby("period"), *sub.groupby("effective")]:
        results.append(dict(rule=name, period=key, **stats(grp)))
summary = pd.DataFrame(results)
summary.to_csv(OUT / "confidence.csv", encoding="utf-8-sig", index=False, float_format="%.6f")
print(summary[summary.period == "later"].iloc[:, :10].round(3).to_string(index=False))
