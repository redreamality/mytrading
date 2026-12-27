import json
import re
from datetime import date

# 同一场公告可发布多个版本；不重复创建股票样本。
ALIASES = {
    "Claude Fable 5.2": "claude-fable-and-mythos-5-2",
    "GPT-6 Sol": "Introducing GPT-6 Sol and Luna",
    "GPT-6 Luna": "Introducing GPT-6 Sol and Luna",
    "GPT-6.2 Astra": "Introducing GPT-6.2 Astra and Sol",
    "GPT-6.2 Sol": "Introducing GPT-6.2 Astra and Sol",
    "MiMo-V2.6-Pro": "MiMo-V2.6-Pro / V2.6-Flash",
    "MiMo-V2.6-Flash": "MiMo-V2.6-Pro / V2.6-Flash",
    "Qwen3.8 Flash": "Qwen3.8-Flash-Next",
    "Mistral Large 4": "Mistral Large 4 Preview",
}


def key(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def attach_feedback(events, path):
    snap = json.loads(path.read_text(encoding="utf8"))
    index = {}
    for event in events:
        if event["kind"] != "模型发布":
            continue
        model, title = event["model"], event["title"]
        for label in {model, title, event["maker"] + model}:
            index.setdefault(key(label), set()).add(model)
    unattached = []
    for record in snap["models"]:
        name = record["name"]
        candidates = index.get(key(ALIASES.get(name, name)), set())
        hits = [e for e in events if e["model"] in candidates and e["kind"] == "模型发布"]
        if not hits:
            unattached.append(record)
            continue
        if len(hits) != 1:
            raise ValueError(f"Ambiguous feedback: {name}")
        e = hits[0]
        diff = date.fromisoformat(record["date"]) - date.fromisoformat(e["date"])
        record["offset"] = diff.days
        if name == "Qwen3.8 Flash":
            record["note"] = "反馈对应同日上线的托管版 Flash，开放状态对应 Flash-Next 权重。"
        e.setdefault("feedback", []).append(record)
    count = sum(bool(e.get("feedback")) for e in events)
    print(f"Feedback: {len(snap['models'])-len(unattached)} versions, {count} events;",
          "unmatched:", [r["name"] for r in unattached])
    return dict(source=snap["source"], updated=snap["updated"], unmatched=unattached)
