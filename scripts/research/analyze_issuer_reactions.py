import json
import re
from collections import Counter, defaultdict
from statistics import median

import pandas as pd

from model_notice_returns import WORK
from release_windows import MARKETS, change, close_series

LABELS = {"开源许可": "开放", "开放权重": "开放", "闭源服务": "闭源", "尚未开放": "尚未开放"}
ISSUERS = {"Google": "Alphabet", "GLM": "智谱"}


def issuer_events(payload):
    names = {name: (s, market) for s, name, market, *_ in payload["stocks"] if market in ("HK", "US")}
    groups, announced, audit = defaultdict(list), defaultdict(set), Counter()
    for i, e in enumerate(payload["events"]):
        maker = e["maker"]
        issuer = names.get(ISSUERS.get(maker, maker))
        if not issuer:
            audit["无直接发行人行情列"] += 1
            continue
        symbol, market = issuer
        windows = payload["windows"][market][i]
        for pos in [0, 1]:
            if windows[pos]:
                announced[symbol].add(windows[pos][1])
        if e["kind"] in ("昇腾适配", "服务更新"):
            audit["非模型或权重发布"] += 1
            continue
        stock = payload["prices"][symbol][i][3]
        if not windows[3] or stock is None or symbol not in e["links"]:
            audit["无五日窗口或尚未上市"] += 1
            continue
        start, end, benchmark = windows[3]
        key = (maker, symbol, market, start, end)
        groups[key].append((e, stock, benchmark))
    return groups, announced, audit


def matched_days(symbol, market, embargo):
    benchmark = close_series(MARKETS[market][2])
    calendar = benchmark.index
    stock = close_series(symbol).reindex(calendar).rename(symbol)
    weekday = pd.to_datetime(calendar).weekday
    # 每个对照的六个收盘价都要远离发行人事件，且终点必须早于本次公告。
    blocked = {calendar.get_loc(d) + k for d in embargo for k in range(5)}

    def measure(start, end, stock_pct, bench_pct):
        i = calendar.get_loc(start)
        assert calendar[i + 5] == end
        assert change(stock, i, i + 5) == stock_pct
        assert change(benchmark, i, i + 5) == bench_pct
        controls, dates = [], []
        for j in range(max(0, i - 120), i - 5):
            if weekday[j + 1] != weekday[i + 1] or not blocked.isdisjoint(range(j, j + 6)):
                continue
            pct = change(stock, j, j + 5)
            if pct is not None:
                controls.append(pct - change(benchmark, j, j + 5))
                dates.append(calendar[j + 1])
        return calendar[i + 1], controls, dates

    return measure


def analyze(payload):
    groups, announced, audit = issuer_events(payload)
    rows, matchers = [], {}
    for (maker, symbol, market, start, end), items in groups.items():
        if symbol not in matchers:
            matchers[symbol] = matched_days(symbol, market, announced[symbol])
        states = {LABELS[e["openness"]["status"]] for e, *_ in items}
        state = next(iter(states)) if len(states) == 1 else "混合"
        audit["去重"] += len(items) - 1
        _, stock, bench = items[0]
        first, controls, dates = matchers[symbol](start, end, stock, bench)
        typical = median(controls) if controls else None
        rows.append(dict(
            maker=maker, symbol=symbol, market=market, state=state,
            dates=";".join(e["date"] for e, *_ in items),
            releases=";".join(e["model"] for e, *_ in items),
            kinds=";".join(e["kind"] for e, *_ in items),
            release_count=len(items), year=first[:4], base=start, first=first, end=end,
            stock_5=stock, benchmark=MARKETS[market][2], benchmark_5=bench, excess_5=stock-bench,
            control_count=len(controls), control_5=typical, control_starts=";".join(dates),
            paired_5=stock-bench-typical if controls else None,
        ))
    assert len(rows) + sum(audit.values()) == len(payload["events"])
    result = pd.DataFrame(rows).sort_values(["first", "maker"])
    assert not result.duplicated(["symbol", "first"]).any()
    print(audit, result.state.value_counts().to_dict())
    return result


def report(result):
    both = result[result.state.isin(["开放", "闭源"])]
    for keys in (["state"], ["year", "state"], ["maker", "state"]):
        summary = both.groupby(keys).agg(
            n=("excess_5", "size"), median=("excess_5", "median"),
            win_pct=("excess_5", lambda s: s.gt(0).mean()*100),
            matched=("paired_5", "count"), control=("control_5", "median"), paired=("paired_5", "median"),
        )
        print(summary.round(3).to_string())
    for keys in (["maker"], ["maker", "year"]):
        pairs = both.groupby([*keys, "state"]).excess_5.median().unstack().dropna()
        diff = pairs["开放"] - pairs["闭源"]
        print(keys, len(diff), "pairs", diff.gt(0).sum(), "positive", round(diff.median(), 3))


if __name__ == "__main__":
    page = (WORK / "release-heatmap.html").read_text(encoding="utf-8")
    embedded = re.search(r'<script id="dataset" type="application/json">(.*?)</script>', page, re.S)
    frame = analyze(json.loads(embedded.group(1)))
    report(frame)
    frame.to_csv(WORK / "issuer-reactions.csv", index=False, float_format="%.6f", encoding="utf-8-sig")
