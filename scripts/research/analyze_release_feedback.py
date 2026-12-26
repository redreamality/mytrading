import json
from functools import lru_cache
from statistics import median

import pandas as pd

from release_windows import CUTOFF, DAILY, MARKETS, ROOT

WORK = ROOT / "research/model-releases"
HTML = (WORK / "release-heatmap.html").read_text(encoding="utf8")
DATA = json.loads(HTML.split('id="dataset" type="application/json">')[1].split("</script>")[0])
EVENTS = [e for e in DATA["events"] if e.get("feedback")]
CODES = {r[0]: r[2] for r in DATA["stocks"]}
PROXY = {"Anthropic": "usAMZN.OQ", "OpenAI": "usMSFT.OQ", "DeepSeek": "usNVDA.OQ"}


@lru_cache(None)
def bars(symbol):
    df = pd.read_csv(DAILY / f"{symbol}.csv", index_col="date").loc[:CUTOFF]
    return df.loc[df.volume > 0, ["open", "close"]]


def post(e, symbol, days, horizon):
    if not symbol:
        return None, None, None
    bench = bars(MARKETS[CODES[symbol]][2])
    start = max([e["date"]] + [v["date"] for v in e["feedback"]])
    day = (pd.Timestamp(start) + pd.Timedelta(days=days)).date().isoformat()
    window = bench.loc[day:].head(horizon)
    stock = bars(symbol).reindex(window.index)
    if len(window) < horizon or stock.isna().any().any():
        return None, None, None
    excess = 100 * (stock.close.iloc[-1]/stock.open.iloc[0] - window.close.iloc[-1]/window.open.iloc[0])
    return window.index[0], window.index[-1], round(excess, 5)


def ordinary(symbol, entry, date):
    market = CODES[symbol]
    ref = bars(MARKETS[market][2])
    stock = bars(symbol).reindex(ref.index)
    cal = ref.index
    start = cal.searchsorted(date)
    day = pd.Timestamp(entry).weekday()
    blocked = set()
    for event in DATA["events"]:
        if event["links"].get(symbol, [None])[0] == "模型发行方":
            pos = cal.searchsorted(event["date"])
            blocked.update(range(pos, pos+10))
    values = []
    for j in range(max(0,start-120),start-4):
        if pd.Timestamp(cal[j]).weekday()!=day or not blocked.isdisjoint(range(j,j+5)):
            continue
        if stock.iloc[j:j+5].isna().any().any():
            continue
        values.append(100*(stock.close.iloc[j+4]/stock.open.iloc[j]-ref.close.iloc[j+4]/ref.open.iloc[j]))
    return len(values), median(values) if values else None


def observation(e):
    f = e["feedback"]
    issuer = next((s for s, link in e["links"].items() if link[0] == "模型发行方"), None)
    sym = issuer or PROXY.get(e["maker"])
    row = dict(date=e["date"], model=e["model"], maker=e["maker"], symbol=sym,
               role="issuer" if issuer else "proxy" if sym else "unlisted",
               gap=max(abs(v["offset"]) for v in f), complete=not any(v["progress"] for v in f))
    for k, hours in enumerate((24,72,168)):
        scores = [v["points"][k][0] for v in f if v["points"][k][0] is not None]
        row[f"s{hours}"] = median(scores) if scores else None
        row[f"n{hours}"] = sum(v["points"][k][1] for v in f)
    for delay, length in [(3,5),(3,1),(3,10),(3,20),(2,5),(5,5),(6,5),(5,10)]:
        a,b,x = post(e,sym,delay,length)
        if (delay,length)==(3,5):
            row.update(entry=a, end=b)
        if (delay,length)==(5,5):
            row.update(entry72=a,end72=b)
        row[f"d{delay}_{length}"] = x
    row["diff"] = round(row["s72"] - row["s24"],3) if row["s24"] is not None else None
    if issuer and row["entry72"]:
        n, control = ordinary(issuer,row["entry72"],e["date"])
        row.update(control_n=n,control=control,paired=row["d5_5"]-control if n else None)
    return row


def corr(frame, a, b):
    z = frame[[a,b]].dropna().rank()
    return len(z), round(float(z[a].corr(z[b])),3)


def community():
    rows = []
    for e in EVENTS:
        for f in e["feedback"]:
            if f["progress"]:
                continue
            (a,n),(b,m),(c,k) = f["points"]
            rows.append(dict(name=f["name"],s=a,n=n,s72=b,n72=m,s7=c,n7=k,later=k-n,
                             later72=k-m,month=f["date"][:7],maker=e["maker"]))
    df = pd.DataFrame(rows)
    assert df.later.min()>=0 and df.later72.min()>=0
    df["change"] = df.s7-df.s
    df["abs24"] = df.change.abs()
    df["abs72"] = (df.s7-df.s72).abs()
    print("complete versions",len(df))
    for a,b in [("s","s7"),("s72","s7"),("s","n"),("n","later"),("n","s7"),
                ("s","later"),("s72","later72"),("n72","later72")]:
        print(a,b,corr(df,a,b))
    print(df[["n","n7","later","change","abs24","abs72"]].median())
    print(df.sort_values("n7",ascending=False).head(6).to_string(index=False))
    print(df.sort_values("change").iloc[[0,1,2,-3,-2,-1]].to_string(index=False))
    for name,z in df.groupby(df.month<"2026-10"):
        print("before October",name,corr(z,"n","later"),corr(z,"n72","later72"))
    print("matched score errors",df.dropna()[["abs24","abs72"]].median())
    print("72h more accurate",(df.abs72<df.abs24).sum(), "within 2",(df.abs72<=2).sum())
    print("top 3 share",df.n7.nlargest(3).sum()/df.n7.sum())
    print("ex top 3",corr(df.drop(df.n7.nlargest(3).index),"n72","later72"))
    print("subsequent comments by 72h bin",df.groupby(df.n72>df.n72.median()).later72.agg(["size","median"]))
    print("72h median",df.n72.median())
    df.to_csv(WORK/"feedback-versions.csv",encoding="utf-8-sig",index=False)
    return df


def main():
    community()
    df = pd.DataFrame([observation(e) for e in EVENTS])
    df.to_csv(WORK / "feedback-reactions.csv",index=False,encoding="utf-8-sig")
    main_sample=df[(df.gap<=1)&(df.role=="issuer")].dropna(subset=["d3_5","s24"]).copy()
    main_sample["market"]=main_sample.symbol.map(CODES)
    late=df[(df.gap<=1)&(df.role=="issuer")].dropna(subset=["d5_5","s72"])
    print("72h",corr(late,"s72","d5_5"),corr(late,"n72","d5_5"))
    q=late.dropna(subset=["diff"])
    print(q[["maker","date","model","symbol","diff","d5_5","d6_5","d5_10"]].to_string(index=False))
    for kind, z in [("total",q),("exact",q[q.gap==0]),("proxy",df[(df.gap<=1)&(df.role=="proxy")]),
                    ("not google",q[q.maker!="Google"]),("pre-Oct",q[q.date<"2026-10"]),
                    ("Oct onwards",q[q.date>="2026-10"]),*q.groupby(q.symbol.map(CODES))]:
        print(kind, corr(z,"diff","d5_5"),corr(z,"diff","d6_5"),corr(z,"diff","d5_10"))
    print(q.groupby(q["diff"]>0).d5_5.agg(["size","median",lambda x:(x>0).sum()]))
    print("paired",corr(q,"diff","paired"),q.groupby(q["diff"]>0).paired.agg(["count","median"]))
    print(pd.crosstab(q.symbol.map(CODES), q["diff"]>0, values=q.d5_5, aggfunc="median"))
    print("leave issuer out",[corr(q[q.maker!=m],"diff","d5_5") for m in q.maker.unique()])
    for market,z in main_sample.groupby("market"):
        print(market,len(z),z.d3_5.median(),(z.d3_5>0).sum(),corr(z,"n24","d3_5"),
              corr(z,"s24","d3_5"),z.n24.median())
    for feature in ["s24","n24"]:
        print(feature,main_sample.groupby(main_sample[feature]>main_sample[feature].median()).d3_5.agg(["size","median"]))
        clean=main_sample[main_sample.gap==0]
        print("exact",corr(clean,feature,"d3_5"))
    for group in ["issuer","proxy","both"]:
        z=df[(df.gap<=1)&(df.s24.notna())]
        if group!="both":
            z=z[z.role==group]
        for y in ("d3_1","d3_5","d3_10","d3_20","d2_5","d5_5"):
            print(group,y,corr(z,"s24",y),corr(z,"n24",y))


if __name__=="__main__":
    main()
