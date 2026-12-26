from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("data/index_rebalance")
OUT = Path("artifacts/research/index_rebalance")
OUT.mkdir(parents=True, exist_ok=True)
rows = pd.concat(pd.read_csv(ROOT / f"{key}.csv", dtype=str) for key in ("csi", "cni", "sse"))
assert not rows.duplicated(["index_name", "effective", "code"]).any()
assert rows.code.str.fullmatch(r"[036]\d{5}").all()
panel = pd.read_pickle(ROOT / "panel.pkl")
close, op, vol, flat = (panel[k] for k in ("close", "open", "volume", "flat"))
days = close.index


def study(group):
    a, e = [days.get_loc(group.iloc[0][k]) for k in ("announcement", "effective")]
    assert a < e - 1
    first = op.iloc[a+1].mask(flat.iloc[a+1])
    raw = pd.DataFrame({
        "pre60": close.iloc[a] / close.iloc[a-60] - 1,
        "pre20": close.iloc[a] / close.iloc[a-20] - 1,
        "gap": op.iloc[a+1] / close.iloc[a] - 1,
        "drift": close.iloc[e-1] / first - 1,
        "last": close.iloc[e-1] / close.iloc[e-2] - 1,
        "day1": close.iloc[e] / close.iloc[e-1] - 1,
    })
    for n in (5, 20, 60):
        raw[f"post{n}"] = close.iloc[e+n-1] / close.iloc[e-1] - 1 if e+n <= len(days) else np.nan
    turnover = (vol.iloc[a-19:a+1] * close.iloc[a-19:a+1]).mean()
    board = raw.index.str[:2]
    ranks = pd.DataFrame({"momentum": raw.pre60, "activity": turnover}).rank(pct=True)
    exclude = rows.loc[rows.effective == days[e], "code"]
    eligible = ~raw.index.isin(exclude) & close.iloc[a].notna()
    baseline = raw[eligible].mean()
    matched = {}
    for code, point in ranks.reindex(group.code.unique()).dropna().iterrows():
        dist = ((ranks - point)**2).sum(axis=1, skipna=False)
        peers = dist[eligible & (board == code[:2])].dropna().nsmallest(10).index
        if len(peers) == 10:
            sample = raw.loc[peers]
            matched[code] = sample.mean().where(sample.count() >= 8)
    diff = raw - pd.DataFrame(matched).T
    stats = pd.concat([raw, raw.sub(baseline).add_prefix("ex_"),
                       diff.add_prefix("match_"), ranks], axis=1)
    return group.join(stats, on="code").assign(next_open=days[a+1], last_close=days[e-1])


def save(df, name):
    df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig", float_format="%.8f")


detail = pd.concat(study(g) for _, g in rows.groupby(["announcement", "effective"]))
save(detail, "events")
cal = detail.groupby(["effective", "last_close", "announcement", "next_open", "index_name", "url"])
calendar = cal.size().reset_index(name="n")
zero = calendar[(calendar.effective == "2024-12-16") & (calendar.index_name == "上证50")]
save(pd.concat([calendar, zero.assign(index_name="科创50", n=0)]).sort_values("effective"), "calendar")
unique = detail.sort_values("announcement").drop_duplicates(["effective", "code"])
save(unique, "unique")
print(len(rows), len(unique), unique.code.nunique())
print(unique.describe().T[["count","mean","50%","min","max"]].round(4))
