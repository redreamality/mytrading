import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts/research"
sys.path.insert(0, str(SCRIPTS))
import feishu_delivery as delivery
import stock_research as stock
from daily_records import dated, save, shanghai_now
from feishu_parts import body, build_messages, validate
from research_pipeline import run

TARGET = shanghai_now().date().isoformat()
HOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/test"


def inputs(out, codes):
    path = out / "snapshots/cn-equity/mktcap" / f"mktcap_{TARGET.replace('-', '')}.csv"
    path.parent.mkdir(parents=True)
    path.write_text("code,name\n000001,甲\n000002,乙\n", "utf-8")
    names = {"000001": "甲", "000002": "乙"}
    save(out / "selection_inputs.json", dict(target_date=TARGET, data_root=str(out), degraded=False))
    save(out / "selection_verification.json", dict(
        target_date=TARGET, ok=True, all_enabled_strategies_completed=True, candidates=codes,
        strategies={"demo": {"picks_count": len(codes)}},
        candidate_details=[{"股票代码": c, "股票名称": names[c]} for c in codes]))
    save(out / "signal_evidence.json", dict(target_date=TARGET, ok=True, results=[
        dict(date=TARGET, code=c, name=names[c], strategy="demo", single_stock_confirmed=True,
             rationale=["信号已复核。"]) for c in codes]))


def report(target, code, name):
    return f"""## {code} {name}
目标交易日：{target}
**主营与结构：**设备。[2020-01-01 年报](https://example.org/a)
**涨价性质：**未查到直接涨价证据。[2020-01-01 半年报](https://example.org/b)
**需求、供给、库存、产能、竞争与客户集中度：**未披露。[2020-01-01 季报](https://example.org/c)
**结论与不确定性：**关注成本变动。
> 飞书摘要：未查到直接涨价证据。
"""


def test_partial_research_resumes_and_sends_once(tmp_path, monkeypatch):
    inputs(tmp_path, ["000001", "000002"])
    calls, posts = [], []

    def research(target, code, name):
        calls.append(code)
        if len(calls) == 1:
            raise ValueError("缺来源")
        return report(target, code, name)

    monkeypatch.setattr(stock, "research_stock", research)
    monkeypatch.setattr(stock, "check_source", lambda c, url: dict(code=c, source=url, ok=True, http_status=200))
    monkeypatch.setattr(delivery, "_post", lambda _, data: posts.append(data) or (200, {"code": 0}))
    monkeypatch.setenv("SYNC_FEISHU_WEBHOOK", HOOK)
    with pytest.raises(ValueError, match="未完成"):
        run(TARGET, tmp_path, "all", deliver=True)
    assert len(posts) == 2 and "待处理：000001" in (tmp_path / "run_report.md").read_text("utf-8")
    assert calls == ["000001", "000002"] and len(posts) == 2
    assert "飞书摘要" not in (tmp_path / "run_report.md").read_text("utf-8")
    assert HOOK not in (tmp_path / "feishu_receipts.json").read_text("utf-8")
    (tmp_path / "feishu_list-1.txt").write_text("已改动", "utf-8")
    with pytest.raises(ValueError, match="正文"):
        run(TARGET, tmp_path, "send", deliver=True)


def test_cli_empty_dry_run_is_read_only(tmp_path):
    inputs(tmp_path, [])
    cmd = [sys.executable, str(SCRIPTS / "run_research_delivery.py"), "all", "--date", TARGET,
           "--out", str(tmp_path), "--dry-run"]
    result = subprocess.run(cmd, check=True, capture_output=True)
    assert json.loads(result.stdout)["parts"] == 2
    assert not (tmp_path / "run_report.md").exists()
    run(TARGET, tmp_path, "all")
    assert "今日无入选股票" in (tmp_path / "feishu_list-1.txt").read_text("utf-8")


def test_wrong_date_and_unconfirmed_inputs_block_research(tmp_path):
    inputs(tmp_path, ["000001"])
    path = tmp_path / "signal_evidence.json"
    data = dated(path, TARGET)
    data["results"][0]["single_stock_confirmed"] = False
    save(path, data)
    with pytest.raises(ValueError, match="信号"):
        run(TARGET, tmp_path, "all")
    save(path, {**data, "target_date": "2000-01-01"})
    with pytest.raises(ValueError, match="日期"):
        run(TARGET, tmp_path, "all")
    with pytest.raises(ValueError, match="披露"):
        stock.parse_stock(TARGET, "000001", "甲", report(TARGET, "000001", "甲").replace("2020", "2099"))


def messages():
    names = {f"{i:06}": f"公司{i}" for i in range(35)}
    reasons = {c: "技术入选：量价确认。基本面研究：" + '测"试' * 10 + "。" for c in names}
    return build_messages(TARGET, names, reasons, limit=340)


def test_multi_part_order_and_size():
    payload = messages()
    for kind in ("list", "reasons"):
        parts = [p for p in payload["parts"] if p["kind"] == kind]
        assert len(parts) > 1 and [c for p in parts for c in p["codes"]] == payload["codes"]
        assert all(len(body(p["text"])) <= 340 for p in parts)
    payload["parts"].reverse()
    with pytest.raises(ValueError):
        validate(payload)


@pytest.mark.parametrize("error", [TimeoutError, KeyboardInterrupt])
def test_interrupted_send_never_retries(tmp_path, monkeypatch, error):
    path = tmp_path / "feishu_receipts.json"
    calls = []

    def post(url, data):
        calls.append(data)
        if len(calls) == 2:
            raise error(url)
        return 200, {"StatusCode": 0}

    monkeypatch.setattr(delivery, "_post", post)
    with pytest.raises((RuntimeError, KeyboardInterrupt)):
        delivery.send(messages(), HOOK, path)
    with pytest.raises(ValueError, match="送达不明"):
        delivery.send(messages(), HOOK, path)
    assert len(calls) == 2 and HOOK not in path.read_text("utf-8")


def test_explicit_failure_resume_checks_all_hashes(tmp_path, monkeypatch):
    path = tmp_path / "receipts.json"
    responses = iter([(200, {"code": 0}), (200, {"code": 0, "StatusCode": 2})])
    monkeypatch.setattr(delivery, "_post", lambda *_: next(responses))
    with pytest.raises(RuntimeError, match="explicit_failure"):
        delivery.send(messages(), HOOK, path, attempts=1)
    changed = messages()
    changed["parts"][-1]["text"] += "修改"
    with pytest.raises(ValueError, match="变更"):
        delivery.send(changed, HOOK, path)
    sent = []
    monkeypatch.setattr(delivery, "_post", lambda _, data: sent.append(data) or (200, {"code": 0}))
    assert delivery.send(messages(), HOOK, path)["ok"]
    assert sent == [body(p["text"]) for p in messages()["parts"][1:]]


def test_concurrent_and_historical_sends_blocked(tmp_path):
    path = tmp_path / "receipts.json"
    with delivery.exclusive(path.with_suffix(".lock")), pytest.raises(FileExistsError):
        delivery.send(messages(), HOOK, path)
    earlier = build_messages("2020-01-01", {}, {}, "无候选")
    with pytest.raises(ValueError, match="历史"):
        delivery.send(earlier, HOOK, path)


def test_bear_gate_sends_zero_picks_with_reason_once(tmp_path, monkeypatch):
    inputs(tmp_path, [])
    path = tmp_path / "selection_verification.json"
    evidence = dated(path, TARGET)
    evidence["strategies"]["demo"]["metadata"] = {"red_layer_gate": {
        "enabled": True, "filtered_count": 19,
        "last_decisions": {TARGET: {"regime": "bear", "allowed": False}},
    }}
    save(path, evidence)
    sent = []
    monkeypatch.setenv("SYNC_FEISHU_WEBHOOK", HOOK)
    monkeypatch.setattr(delivery, "_post", lambda _, data: sent.append(json.loads(data)["content"]["text"])
                        or (200, {"code": 0, "StatusCode": 0}))
    for _ in range(2):
        assert run(TARGET, tmp_path, "all", deliver=True)["notification_complete"]
    assert len(sent) == 2 and "无入选股票" in sent[0]
    assert "空头区间" in sent[1] and "拦截 19 条信号" in sent[1]
