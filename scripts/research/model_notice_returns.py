from pathlib import Path
import json

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "research/model-releases"
PRICES = ROOT / "data/model-release-daily"
LINKS = {
    "OpenAI": [("usMSFT.OQ", "2019-07-22")],
    "Gemini": [("usGOOGL.OQ", "2004-08-19"), ("usAVGO.OQ", "2026-04-07")],
    "Anthropic": [("usAMZN.OQ", "2023-09-25"), ("usANT.OQ", "2026-11-19")],
    "DeepSeek": [("usNVDA.OQ", "2024-05-07"), ("usAMZN.OQ", "2026-02-10")],
    "GLM": [("hk02513", "2026-01-08"), ("usAMZN.OQ", "2026-02-10")],
    "MiniMax": [("hk00100", "2026-01-09"), ("usAMZN.OQ", "2026-02-10")],
}


def load(symbol):
    bars = pd.read_csv(PRICES / f"{symbol}.csv", index_col="date", parse_dates=True)
    assert bars.index.is_unique and bars.index.is_monotonic_increasing
    assert (bars[["open", "close"]] > 0).all().all() and (bars.volume >= 0).all()
    return bars.loc[bars.volume > 0]


def observations(events):
    rows = []
    for maker, links in LINKS.items():
        for sym, start in links:
            hk = sym.startswith("hk")
            stock = load(sym)
            bench = load("hk02800" if hk else "usQQQ.OQ")
            calendar = bench.index
            sb, bb = stock.close.reindex(calendar), bench.close
            candidates = []
            for event in (e for e in events if e["maker"] == maker):
                if event["date"] < start:
                    continue
                local = pd.Timestamp(event["date"])
                known = bool(event["utc"])
                if known:
                    dt = pd.Timestamp(event["utc"]).tz_convert("Asia/Hong_Kong" if hk else "America/New_York")
                    local = dt.tz_localize(None).normalize()
                    # None of the timed notices falls on an exchange half day.
                    idx = calendar.searchsorted(local, side="right" if dt.hour >= 16 else "left")
                else:
                    idx = calendar.searchsorted(local)
                candidates.append((idx, event, known))
            excluded = {idx + k for idx, _, _ in candidates for k in range(-1, 6)}
            for idx, e, known in candidates:
                anchors = [("main", idx)]
                if not known and idx < len(calendar) and calendar[idx] == pd.Timestamp(e["date"]):
                    anchors.append(("after_close", idx + 1))
                for scenario, i in anchors:
                    if not 0 < i < len(calendar) or pd.isna(sb.iloc[i-1:i+1]).any():
                        continue
                    r = dict(maker=maker, model=e["model"], date=e["date"], utc=e["utc"], symbol=sym,
                             scenario=scenario, session=calendar[i].date(), benchmark="2800.HK" if hk else "QQQ")
                    for h in [1, 3, 5]:
                        j = i+h-1
                        if j >= len(calendar) or pd.isna(sb.iloc[i-1:j+1]).any():
                            continue
                        a, b = sb.iloc[j]/sb.iloc[i-1]-1, bb.iloc[j]/bb.iloc[i-1]-1
                        r.update({f"stock_{h}": a*100, f"bench_{h}": b*100, f"excess_{h}": (a-b)*100})
                    ctrl = [j for j in range(max(1,i-90),i) if j not in excluded
                            and calendar[i].weekday() == calendar[j].weekday()
                            and sb.iloc[j-1:j+1].notna().all()]
                    r["control_n"] = len(ctrl)
                    if ctrl:
                        r["control_median"] = ((sb.pct_change(fill_method=None)-bb.pct_change()).iloc[ctrl]*100).median()
                    rows.append(r)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    main = observations(json.loads((WORK/"notices.json").read_text(encoding="utf-8")))
    main.to_csv(WORK/"daily-reactions.csv", index=False, encoding="utf-8-sig", float_format="%.5f")
    primary = main.loc[main.scenario.eq("main")].copy()
    for keys in [["maker","symbol"], ["maker","symbol","period"]]:
        primary["period"] = primary.date.str[:4]
        summary = primary.groupby(keys).agg(n=("excess_1","count"), median=("excess_1","median"),
                      positive=("excess_1",lambda x:(x>0).mean()), median_3=("excess_3","median"),
                      median_5=("excess_5","median"), typical_control=("control_median","median"))
        print(summary.round(3).to_string())
