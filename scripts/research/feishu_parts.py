from __future__ import annotations

import json
import re

from daily_records import require, stamp_for

TITLES = {"list": "选股清单", "reasons": "入选理由"}


def body(text):
    return json.dumps({"msg_type": "text", "content": {"text": text}}, ensure_ascii=False).encode()


def split(target, kind, entries, limit=18000):
    title = target + " " + TITLES[kind]
    separator = "\n" if kind == "list" else "\n\n"
    groups, group = [], []
    longest = f"（{len(entries)}/{len(entries)}）" if len(entries) > 1 else ""
    for entry in entries:
        def size(rows):
            return len(body(title + longest + "\n" + separator.join(text for _, text in rows)))
        if group and size(group + [entry]) > limit:
            groups.append(group)
            group = []
        require(size([entry]) <= limit, f"{entry[0] or kind} 单条内容超限")
        group.append(entry)
    groups.append(group)
    for i, rows in enumerate(groups, 1):
        suffix = f"（{i}/{len(groups)}）" if len(groups) > 1 else ""
        yield dict(id=f"{kind}-{i}", kind=kind, codes=[c for c, _ in rows if c],
                   text=title + suffix + "\n" + separator.join(t for _, t in rows))


def build_messages(target, names, reasons, note="", scenario="complete", limit=18000):
    listed = [(c, f"{c} {n}") for c, n in names.items()]
    explained = [("", note)] if note else []
    if not names:
        listed = [("", {"complete": "今日无入选股票", "closed": "今日休市，不选股",
                        "incomplete": "本轮未完成，暂无有效完整选股清单"}[scenario])]
    explained.extend((c, f"{c} {n}：{reasons[c]}") for c, n in names.items())
    parts = [*split(target, "list", listed, limit), *split(target, "reasons", explained, limit)]
    messages = dict(target_date=target, scenario=scenario, codes=list(names), parts=parts,
                    preflight={"ok": True, "date_and_order_verified": True})
    validate(messages)
    return messages


def validate(messages):
    target, codes, parts = (messages[k] for k in ("target_date", "codes", "parts"))
    stamp_for(target)
    require(messages["preflight"]["ok"] is True and messages["scenario"] in
            ("complete", "closed", "incomplete"), "无效发送预检")
    require(isinstance(codes, list) and len(codes) == len(set(codes)) and
            all(re.fullmatch("[0-9]{6}", c) for c in codes), "候选代码重复或格式错误")
    kinds = [p["kind"] for p in parts]
    require(set(kinds) == set(TITLES) and kinds == sorted(kinds), "必须先发全部清单再发理由")
    names = {}
    for kind, title in TITLES.items():
        group = [p for p in parts if p["kind"] == kind]
        require([c for p in group for c in p["codes"]] == codes, f"{kind} 候选顺序或覆盖错误")
        for i, part in enumerate(group, 1):
            suffix = f"（{i}/{len(group)}）" if len(group) > 1 else ""
            text = part["text"]
            heading, _, content = text.partition("\n")
            require(part["id"] == f"{kind}-{i}" and heading == f"{target} {title}{suffix}"
                    and content.strip() and len(body(text)) <= 18000, f"{kind} 序号、标题或长度错误")
            lines = [line for line in content.splitlines() if line.strip()]
            rows = [line for line in lines if re.match(r"^[0-9]{6} ", line)]
            require([line[:6] for line in rows] == part["codes"], "分片正文与代码不符")
            if kind == "list" and codes:
                require(rows == lines and rows, "清单内容错误")
                names.update({line[:6]: line[7:] for line in rows})
            for line in rows:
                code = line[:6]
                require(names[code].strip() and names[code] != code, "缺股票名称")
                if kind == "reasons":
                    require(line.startswith(f"{code} {names[code]}：") and "基本面研究：" in line,
                            f"{code} 理由缺失或名称不一致")
    return names
