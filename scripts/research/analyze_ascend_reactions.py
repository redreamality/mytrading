import json

import pandas as pd

from model_notice_returns import WORK
from release_table.evidence import STOCKS, timeline
from release_table.expansion import additions
from release_windows import CUTOFF, DATA, close_series, spans


SYMBOLS = {s[0]: s[3] for s in STOCKS if s[2] == "CN"}
INDEX = "sh000300"


def disclosure_date(e):
    if e["utc"]:
        return pd.Timestamp(e["utc"]).tz_convert("Asia/Shanghai").date().isoformat()
    return e["date"]


def reactions():
    original = json.loads((WORK / "notices.json").read_text(encoding="utf8"))
    events = [e for e in [*timeline(original), *additions()] if e["ascend"]]
    events.sort(key=disclosure_date)
    index = close_series(INDEX)
    assert index.index[-1] == CUTOFF and index.notna().all()
    prices = pd.DataFrame({s: close_series(s) for s in SYMBOLS}, index=index.index)
    prices[INDEX] = index
    opens = {}
    for s in prices:
        path = DATA / ("index" if s == INDEX else "kline/cn-equity/day/qfq") / f"{s}.csv"
        opens[s] = pd.read_csv(path, index_col="date").open.reindex(index.index)
    opens = pd.DataFrame(opens)
    cal = prices.index
    bases = [int(cal.searchsorted(disclosure_date(e), side="right")) - 1 for e in events]
    for h, col in [(1, 1), (5, 3), (20, 6)]:
        returns = (prices.shift(-h) / prices - 1) * 100
        returns = returns.where(prices.rolling(h + 1).count().shift(-h) == h + 1)
        for e, b in zip(events, bases):
            day = disclosure_date(e)
            known = [s for s, when in SYMBOLS.items() if when <= day]
            assert set(known) == set(e["links"]) & SYMBOLS.keys()
            span = list(spans(e, cal, "Asia/Shanghai", 15))[col]
            assert span == ((b, b+h) if b+h < len(cal) else None)
            raw = returns[list(SYMBOLS)].mean(axis=1, skipna=False)
            basket = returns[known].mean(axis=1, skipna=False)
            excess = basket - returns[INDEX]
            # 对照只取此前已知合作关系的交易日，避开前次披露及其反应窗口。
            earliest = max(SYMBOLS[s] for s in known)
            controls = [
                k for k in range(max(0, b - 120), b - h)
                if cal[k] >= earliest and not any(k < a + h and k + h >= a for a in bases if a < b)
            ]
            control = excess.iloc[controls].dropna()
            bench = returns[INDEX].iloc[b]
            net = None
            if span and pd.notna(excess.iloc[b]):
                gross = prices.iloc[b+h] / opens.iloc[b+1]
                net = 100 * (gross[known].mean(skipna=False) - gross[INDEX])
            yield dict(
                date_cn=day, maker=e["maker"], model=e["model"], horizon=h, from_open_pp=net,
                known="|".join(known), base_close=cal[b], next_day=cal[b+1],
                end=cal[b+h] if span else None, basket_pct=basket.iloc[b], csi300_pct=bench,
                excess_pp=excess.iloc[b], all_three_pp=raw.iloc[b]-bench,
                control_n=len(control), control_median_pp=control.median(),
                control_win_pct=100 * (control > 0).mean() if len(control) else None,
                gap_pp=excess.iloc[b]-control.median(),
                overlaps_later=any(b < a < b+h for a in bases),
                **{f"ret_{s}": returns[s].iloc[b] for s in SYMBOLS},
                disclosure=e["ascend"][0], url=e["ascend"][1],
            )


if __name__ == "__main__":
    frame = pd.DataFrame(reactions())
    frame.to_csv(WORK / "ascend-reactions.csv", index=False, encoding="utf-8-sig", float_format="%.6f")
    for h, sample in frame.dropna(subset=["excess_pp"]).groupby("horizon"):
        print(h, sample[["model", "excess_pp", "control_median_pp", "gap_pp"]].round(2).to_string(index=False))
        for label, df in [("all", sample), ("3 known", sample[sample.known.str.count("[|]") == 2]),
                          ("2026", sample[sample.date_cn.str.startswith("2026")]),
                          ("no overlap", sample[~sample.overlaps_later]),
                          ("ex-best", sample.drop(sample.excess_pp.idxmax()))]:
            xs = df.excess_pp
            print("from open", label, round(df.from_open_pp.median(),3), (df.from_open_pp>0).sum(), len(df))
            print(label, len(xs), int((xs > 0).sum()), "median/mean, ctrl med, gap med, wins over ctrl, ctrl win",
                  round(xs.median(), 3), round(xs.mean(), 3), round(df.control_median_pp.median(), 3),
                  round(df.gap_pp.median(), 3), int((df.gap_pp > 0).sum()), round(df.control_win_pct.mean(), 2))
