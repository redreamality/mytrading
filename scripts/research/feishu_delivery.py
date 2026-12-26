from __future__ import annotations

import re
import time
from datetime import datetime

import requests

from daily_records import dated, digest, exclusive, require, save, shanghai_now
from feishu_parts import body, validate


def outcome(status, codes):
    if status >= 500 or status == 408 or 300 <= status < 400:
        return "unknown"
    if codes and all(type(c) is int for c in codes):
        if any(c != 0 for c in codes):
            return "explicit_failure"
        if 200 <= status < 300:
            return "confirmed_success"
    if 400 <= status < 500 and status != 408:
        return "explicit_failure"
    return "unknown"


def audit(messages, receipts):
    validate(messages)
    target, records = messages["target_date"], receipts["messages"]
    require(receipts["target_date"] == target, "回执日期不符")
    expected = {p["id"]: digest(body(p["text"])) for p in messages["parts"]}
    require(list(records) == list(expected)[:len(records)] and
            receipts.get("manifest", expected) == expected, "分片顺序或正文变更")
    results, last_time = [], None
    for part in messages["parts"]:
        key = part["id"]
        record = records.get(key, {})
        status = record.get("status", "not_attempted")
        attempts = record.get("attempts", [])
        if key in records:
            require(not results or results[-1]["status"] == "confirmed_success", "前序未确认")
            require(record["kind"] == part["kind"] and record["payload_sha256"] == expected[key]
                    and record["bytes"] == len(body(part["text"])), f"{key} 请求体与回执不符")
            require(status in ("in_flight", "confirmed_success", "explicit_failure", "unknown")
                    and (status == "in_flight" or attempts), f"{key} 回执不完整")
            for i, row in enumerate(attempts):
                current = datetime.fromisoformat(row["at"])
                require(last_time is None or current >= last_time, "回执时间逆序")
                last_time = current
                result = outcome(row.get("http_status", 0), row.get("business_codes", []))
                final = i == len(attempts) - 1 and status != "in_flight"
                require(result == (status if final else "explicit_failure"), f"{key} 回执状态矛盾")
        last = attempts[-1] if attempts else {}
        results.append(dict(id=key, status=status, attempts=len(attempts),
                            http_status=last.get("http_status"), business_codes=last.get("business_codes", [])))
    confirmed = sum(r["status"] == "confirmed_success" for r in results)
    return dict(target_date=target, ok=confirmed == len(results), confirmed_parts=confirmed,
                results=results, codes=messages["codes"], scenario=messages["scenario"])


def _post(webhook, data):
    with requests.Session() as session:
        session.trust_env = False
        response = session.post(webhook, data=data, timeout=(8, 30), allow_redirects=False,
                                headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            payload = response.json()
        except ValueError:
            payload = None
        return response.status_code, payload


def send(messages, webhook, receipt_path, attempts=3):
    validate(messages)
    target = messages["target_date"]
    require(target == shanghai_now().date().isoformat(), "禁止历史回放发送")
    require(re.fullmatch(r"https://open\.feishu\.cn/open-apis/bot/v2/hook/[a-z0-9-]+", webhook),
            "未配置有效的 SYNC_FEISHU_WEBHOOK")
    with exclusive(receipt_path.with_suffix(".lock")):
        receipts = dated(receipt_path, target) if receipt_path.exists() else dict(
            target_date=target, messages={}, destination_sha256=digest(webhook.encode()),
            manifest={p["id"]: digest(body(p["text"])) for p in messages["parts"]})
        result = audit(messages, receipts)
        if result["ok"]:
            return receipts
        require(receipts.get("destination_sha256") == digest(webhook.encode()) and "manifest" in receipts,
                "旧回执缺发送目标或目标变更，需人工核实")
        for part in messages["parts"]:
            key = part["id"]
            data = body(part["text"])
            record = receipts["messages"].setdefault(key, dict(kind=part["kind"], bytes=len(data),
                                                    payload_sha256=digest(data), attempts=[]))
            if record.get("status") == "confirmed_success":
                continue
            require(record.get("status") not in ("unknown", "in_flight"), f"{key} 送达不明，禁止重发")
            for number in range(attempts):
                start = shanghai_now()
                require(start.date().isoformat() == target, "禁止跨日发送")
                record.update(status="in_flight", at=start.isoformat())
                receipts["ok"] = False
                save(receipt_path, receipts)
                observation = {"at": record["at"]}
                try:
                    status, payload = _post(webhook, data)
                    codes = [payload[k] for k in ("code", "StatusCode")
                             if isinstance(payload, dict) and k in payload]
                    if not all(type(c) is int for c in codes):
                        codes = []
                    observation.update(http_status=status, business_codes=codes)
                    record["status"] = outcome(status, codes)
                except (requests.RequestException, OSError) as exc:
                    record["status"] = "unknown"
                    observation["error_type"] = type(exc).__name__
                record["attempts"].append(observation)
                record["at"] = shanghai_now().isoformat()
                receipts["ok"] = audit(messages, receipts)["ok"]
                save(receipt_path, receipts)
                if record["status"] == "confirmed_success":
                    break
                if record["status"] == "unknown" or number + 1 == attempts:
                    raise RuntimeError(f"{key} 未确认：{record['status']}")
                time.sleep(5 * 2 ** number)
        return receipts
