import csv
from datetime import date, timedelta
from statistics import median

import pandas as pd

from release_windows import CUTOFF, DATA
from .evidence import STOCKS

# 上轮 38 个完整版本首 72 小时评论中位数 122.5；后续快照固定阈值。
MIN_HEAT = 123
PARTNERS = {s[0]: s[3] for s in STOCKS if s[2] == "CN"}
PR = "https://github.com/vllm-project/vllm-ascend/pull/"
FIRST_DAY = {
    "Qwen4-35B-A3B": ("12 月 4 日合入 A2、A3、950DT 首日实验性部署教程。", PR+"24680"),
}


def metrics(e):
    versions = e["feedback"]
    dates = [date.fromisoformat(v["date"]) for v in versions]
    day = date.fromisoformat(e["date"])
    delay = max(abs((d-day).days) for d in dates)
    ready = all(not v["progress"] or int(v["progress"][2:]) >= 3 for v in versions)
    first, third = [[v["points"][k][0] for v in versions] for k in (0,1)]
    a, b = [sum(v["points"][k][1] for v in versions) for k in (0,1)]
    available = ready and None not in first + third
    diff = round(median(third)-median(first),3) if available else None
    accel = round((b-a)/(2*a),4) if a and ready else None
    opened = e["openness"]["status"] in {"开放权重","开源许可"}
    evidence = e["ascend"] if e["model"] in {*FIRST_DAY,"M4"} else None
    extra = e["model"] == "V4.1-Flash"
    reason = ("未满 72 小时" if not ready else "日期差超过 1 天" if delay>1 else
              "缺少评分" if not available else "")
    rules = [not reason, b>=MIN_HEAT, diff is not None and diff>0, opened, bool(evidence)]
    stage = next((k for k,r in enumerate(rules) if not r),len(rules))
    reason = reason or ["","热度不足","口碑未改善","首发未开放权重","缺同日适配证据","四项命中"][stage]
    anchor = max([day,*dates]) + timedelta(days=5)
    return dict(n24=a,n72=b if ready else None,delta=diff,acceleration=accel,opened=opened,
                support=evidence[0] if evidence else "",proof=evidence[1] if evidence else "",
                stage=stage,reason=reason,anchor=anchor.isoformat(),gap=delay,
                next_proof=PR+"16294" if extra else "")


def prices():
    index = pd.read_csv(DATA/"index/sh000300.csv",index_col="date").loc[:CUTOFF]
    series = {"index": index[["open","close"]]}
    for s in PARTNERS:
        bars = pd.read_csv(DATA/"kline/cn-equity/day/qfq"/f"{s}.csv",index_col="date")
        series[s] = bars.loc[bars.volume>0, ["open","close"]].reindex(index.index)
    return index.index, pd.concat(series,axis=1)


def performance(cal, df, row):
    codes = [s for s, d in PARTNERS.items() if d<=row["date"]]
    pos = cal.searchsorted(row["anchor"])
    row.update(basket="|".join(codes),entry=cal[pos] if pos<len(cal) else None)
    for h in [5,10,20]:
        window = df.iloc[pos:pos+h]
        valid = len(window)==h and window.loc[:,["index",*codes]].gt(0).all().all()
        net = None
        if valid and codes:
            gross = window["index","close"].iloc[-1]/window["index","open"].iloc[0]
            returns = [window[c,"close"].iloc[-1]/window[c,"open"].iloc[0] for c in codes]
            net = round((sum(returns)/len(codes)-gross)*100,4)
        row[f"end{h}"] = window.index[-1] if net is not None else None
        row[f"x{h}"] = net


def evaluate(events, folder, updated):
    calendar, df = prices()
    assert calendar[-1]==CUTOFF
    rows = []
    for e in events:
        if not e.get("feedback"):
            continue
        row = dict(date=e["date"],maker=e["maker"],model=e["model"],snapshot=updated,**metrics(e))
        performance(calendar,df,row)
        e["signal"] = row
        rows.append(row)
    with (folder/"release-signals.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Signal stages:",[sum(r["stage"]>=i for r in rows) for i in range(6)])
    return MIN_HEAT
