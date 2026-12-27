import json
from collections import Counter
from pathlib import Path

from model_notice_returns import WORK
from release_table.evidence import STOCKS, timeline
from release_table.expansion import LISTINGS, additions
from release_table.hardware import HARDWARE
from release_table.materials import MATERIALS
from release_table.openness import classify
from release_table.sentiment import attach_feedback
from release_table.signals import evaluate
from release_table.suppliers import UPSTREAM
from release_windows import CUTOFF, market_data


def render():
    events = timeline(json.loads((WORK / "notices.json").read_text(encoding="utf-8")))
    for e in events:
        e["openness"] = classify(e)
        if e["maker"] == "Gemini":
            e["maker"] = "Google"
        e["modality"] = "视觉理解" if e["model"] in {"Text-01/VL-01", "V4-Flash-Vision-Exp"} else "通用"
        if e["model"] == "GLM-4-9B 开放权重":
            e["kind"] = "权重开放"
    events.extend(additions())
    events.sort(key=lambda e: e["date"], reverse=True)
    assert len({(e["maker"], e["model"], e["date"]) for e in events}) == len(events)
    stocks = [s for market in ("CN", "HK", "US") for s in STOCKS + LISTINGS if s[2] == market]
    parts = {}
    for code, name, stage, part, tier, date, note, url in [*UPSTREAM, *MATERIALS]:
        parts[code] = dict(stage=stage, product=part, tier=tier)
        stocks.append((code, name, "CN", date, note, url))
    for e in events:
        status = e["openness"]
        if status["status"] == "服务更新":
            e["kind"] = "服务更新"
        if e["modality"] not in {"通用", "视觉理解", "图像", "视频", "音频"}:
            raise ValueError(f"Unknown modality: {e['model']}")
        if not status["note"] or not status["source"].startswith("https://") or status["status"] not in {
            "开源许可", "开放权重", "尚未开放", "闭源服务", "服务更新",
        }:
            raise ValueError(f"Missing release evidence: {e['model']}")
        for sym, _, _, date, note, url in stocks[-len(parts):]:
            if e["ascend"] and parts[sym]["tier"] == "昇腾" and date <= e["date"]:
                e["links"][sym] = (note, url)
    community = attach_feedback(events, WORK / "release-sentiment.json")
    community["threshold"] = evaluate(events, WORK, community["updated"])
    prices, windows, paths, sessions = market_data(events, stocks)
    assert set(prices) == {s[0] for s in stocks} and len(stocks) == len(prices)
    payload = dict(events=events, stocks=stocks, prices=prices, windows=windows, paths=paths,
                   sessions=sessions, parts=parts, hardware=HARDWARE, community=community)
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    src = Path(__file__).parent / "release_table"
    page = (src / "table.html").read_text(encoding="utf8")
    for name in ("theme.css", "monthly.css", "sentiment.css", "matrix.js", "filters.js", "details.js",
                 "supply.js", "monthly.js", "sentiment.js", "signals.js", "signals.css"):
        page = page.replace("@" + name, (src / name).read_text(encoding="utf8"))
    page = page.replace("@cutoff", CUTOFF).replace("@payload", data.replace("<", r"\u003c"))
    output = WORK / "release-heatmap.html"
    output.write_text(page, encoding="utf-8")
    print(Counter(e["maker"] for e in events))
    print(Counter(e["modality"] for e in events))
    print(output, len(events), "events;", sum(bool(e["ascend"]) for e in events), "Ascend")


if __name__ == "__main__":
    render()
