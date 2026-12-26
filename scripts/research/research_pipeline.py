from __future__ import annotations

from daily_records import dated, digest, exclusive, require, save, shanghai_now, write_text
from feishu_delivery import audit, send
from feishu_destination import webhook
from feishu_parts import body, build_messages, validate
from selection_evidence import verified_inputs
from stock_research import collect


def compose(target, names, technical, strategies, note, records, errors):
    counts = "；".join(f"{k}={v['picks_count']}" for k, v in strategies.items())
    lines = [f"# {target} 当日选股与逐股调研", "", f"启用策略：{counts}；去重候选 {len(names)} 只。", ""]
    for key, item in strategies.items():
        gate = item.get("metadata", {}).get("red_layer_gate", {})
        decision = gate.get("last_decisions", {}).get(target, {})
        if (gate.get("enabled") and decision.get("regime") == "bear"
                and decision.get("allowed") is False):
            label = "线生命周期策略" if key == "bbi_kdj_line_lifecycle" else key
            note += f"0AMV 处于空头区间，{label}禁止新开仓，拦截 {gate['filtered_count']} 条信号。"
    if note:
        lines += [note, ""]
    if errors:
        warning = f"研究未完成，已核验 {len(records)}/{len(names)} 只；待处理：{'、'.join(errors)}。"
        lines += [warning, ""]
    elif not names:
        note += f"全部启用策略运行完成：{counts}；合并去重候选 0 只。"
        lines += ["今日无入选股票，未启动逐股研究。", ""]
    reasons = {}
    for stock in records:
        code = stock["code"]
        signal = f"技术入选：{technical[code]}。"
        reasons[code] = signal + "基本面研究：" + stock["brief"]
        lines += [f"## {code} {names[code]}", "", signal, "", stock["body"], ""]
    if errors:
        messages = build_messages(target, {}, {}, note + warning, "incomplete")
    else:
        messages = build_messages(target, names, reasons, note)
    return "\n".join(lines), messages


def inspect_delivery(out, target):
    messages = dated(out / "feishu_messages.json", target)
    names = validate(messages)
    if messages["scenario"] == "complete":
        selection = dated(out / "selection_verification.json", target)
        require(selection["ok"] and selection["candidates"] == messages["codes"] and
                names == {r["股票代码"]: r["股票名称"] for r in selection["candidate_details"]},
                "清单与选股不符")
    for part in messages["parts"]:
        require((out / f"feishu_{part['id']}.txt").read_text("utf-8") == part["text"], "分片正文已变更")
    preflight = out / "delivery_preflight.json"
    if preflight.exists():
        check = dated(preflight, target)
        if "report_body_sha256" in check:
            report = (out / "run_report.md").read_text("utf-8").split("\n\n## 飞书发送", 1)[0]
            require(check == manifest(messages, report), "预检后的报告或消息已变更")
    path = out / "feishu_receipts.json"
    receipts = dated(path, target) if path.exists() else dict(target_date=target, messages={})
    return messages, audit(messages, receipts)


def manifest(messages, report):
    return dict(target_date=messages["target_date"], codes=messages["codes"],
                ok=messages["scenario"] != "incomplete", report_body_sha256=digest(report.rstrip().encode()),
                message_parts=[dict(id=p["id"], bytes=len(body(p["text"])),
                                    payload_sha256=digest(body(p["text"]))) for p in messages["parts"]])


def finish(out, messages, report, verification):
    target = messages["target_date"]
    _, result = inspect_delivery(out, target)
    lines = [report.rstrip(), "", "## 飞书发送", ""]
    labels = {"confirmed_success": "已确认成功", "unknown": "送达不明", "in_flight": "送达不明",
              "explicit_failure": "明确失败", "not_attempted": "未发送"}
    for row in result["results"]:
        lines.append(f"- `{row['id']}`：{labels[row['status']]}，尝试 {row['attempts']} 次。")
    final = "\n".join(lines) + "\n"
    write_text(out / "run_report.md", final)
    save(out / "notification_verification.json", result)
    summary = dict(target_date=target, data_processing_complete=verification["ok"],
                   notification_complete=result["ok"], task_complete=verification["ok"] and result["ok"],
                   candidates=verification["candidates"], researched=verification["record_count"],
                   source_links_checked=verification["source_links_checked"], degraded=verification["degraded"],
                   report_sha256=digest(final.encode()), parts=len(messages["parts"]),
                   confirmed_parts=result["confirmed_parts"])
    save(out / "completion_verification.json", summary)
    return summary


def run(target, out, action, *, research_dir=None, dry_run=False, deliver=False, closed=False):
    if action == "validate":
        return inspect_delivery(out, target)[1]
    if dry_run:
        return process(target, out, action, research_dir or out, True, False, closed)
    require(target == shanghai_now().date().isoformat(), "历史日期仅允许 --dry-run 或 validate")
    with exclusive(out / "research_delivery.lock"):
        return process(target, out, action, research_dir or out, False, deliver, closed)


def process(target, out, action, base, dry, deliver, closed):
    attempted = (out / "feishu_receipts.json").exists()
    if attempted and not dry:
        _, result = inspect_delivery(out, target)
        require(not any(r["status"] in ("unknown", "in_flight") for r in result["results"]),
                "送达不明，禁止自动重发")
    if closed:
        records, errors, names, note = [], {}, {}, ""
        report = f"# {target} 休市\n\n今日休市，未运行选股和逐股研究。\n"
        messages = build_messages(target, {}, {}, "今日休市，未运行选股和逐股研究。", "closed")
    else:
        names, technical, strategies, note = verified_inputs(out, target)
        legacy = dry and target < shanghai_now().date().isoformat() and not (out / "selection_inputs.json").exists()
        records, errors = collect(target, out, names, base, action in ("research", "all"),
                                  offline=dry or attempted or action == "send", legacy=legacy)
        report, messages = compose(target, names, technical, strategies, note, records, errors)
    verification = dict(target_date=target, ok=not errors, research_completed=not errors,
                        candidates=len(names), record_count=len(records), degraded=bool(note),
                        researched_codes=[r["code"] for r in records], errors=errors,
                        source_links_checked=sum(len(r["urls"]) for r in records),
                        reports=[dict(code=r["code"], sha256=r["sha256"]) for r in records])
    if action == "send" or (attempted and not dry):
        existing, _ = inspect_delivery(out, target)
        require(existing == messages and dated(out / "research_verification.json", target) == verification
                and dated(out / "delivery_preflight.json", target) == manifest(messages, report),
                "已预检的研究或消息内容发生变化")
    if dry:
        require(not errors, str(errors))
        return dict(verification, parts=len(messages["parts"]), dry_run=True)
    if not attempted and action != "send":
        save(out / "research_verification.json", verification)
        for part in messages["parts"]:
            write_text(out / f"feishu_{part['id']}.txt", part["text"])
        save(out / "feishu_messages.json", messages)
        write_text(out / "run_report.md", report)
        save(out / "delivery_preflight.json", manifest(messages, report))
    summary = finish(out, messages, report, verification)
    if deliver and not summary["notification_complete"]:
        try:
            send(messages, webhook(), out / "feishu_receipts.json")
        finally:
            summary = finish(out, messages, report, verification)
    require(not errors, f"逐股研究未完成：{errors}")
    return summary
