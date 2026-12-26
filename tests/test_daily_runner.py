from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("run_daily", Path("scripts/ops/run_daily.py"))
assert _spec and _spec.loader
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
load_state, parse_day, save_state, target_day, freeze_inputs = (
    _module.load_state, _module.parse_day, _module.save_state, _module.target_day,
    _module.freeze_inputs,
)


def test_parse_day_and_weekend_roll_back() -> None:
    assert parse_day("2026/12/16") == dt.date(2026, 12, 16)
    assert target_day("2026-12-20") == dt.date(2026, 12, 18)


def test_checkpoint_is_date_bound_and_atomic(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    state = {"target_date": "2026-12-16", "stages": {"sync": {"status": "ok"}}, "events": []}
    save_state(path, state)
    assert json.loads(path.read_text(encoding="utf-8")) == state
    assert load_state(path, dt.date(2026, 12, 16)) == state
    with pytest.raises(RuntimeError, match="checkpoint date mismatch"):
        load_state(path, dt.date(2026, 12, 17))


def test_freeze_inputs_excludes_stale_active_market(tmp_path: Path) -> None:
    (tmp_path / "kline").mkdir()
    (tmp_path / "kline" / "000001.csv").write_text("date\n2026-12-16\n", encoding="utf-8")
    active = tmp_path / "active_market_value"
    active.mkdir()
    (active / "0amv_daily.csv").write_text("date\n2026-12-15\n", encoding="utf-8")
    frozen = freeze_inputs(dt.date(2026, 12, 16), tmp_path, include_active=False)
    assert (frozen / "kline" / "000001.csv").exists()
    assert not (frozen / "active_market_value" / "0amv_daily.csv").exists()


def test_daily_runner_generates_empty_report_and_resumes_without_resync(tmp_path, monkeypatch):
    import sys
    import research_pipeline
    import selection_evidence

    now = dt.datetime(2026, 12, 15, 17)
    day = now.date()
    target = day.isoformat()
    out = tmp_path / "sync" / "20261215"
    frozen = tmp_path / "data/selection_inputs/20261215"
    paths = selection_evidence.MarketDataPaths(frozen)
    bar = paths.kline_day_path(code="000001", adjust="qfq")
    bar.parent.mkdir(parents=True)
    bar.write_text("date,close\n2026-12-15,10\n", "utf-8")
    snapshot = paths.mktcap_snapshot_path(yyyymmdd="20261215")
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text("code,name\n000001,甲\n", "utf-8")
    selection = tmp_path / "artifacts/selection/20261215"
    selection.mkdir(parents=True)
    summary = dict(date=target, total_stocks=1, strategies={"demo": dict(picks_count=0, metadata={})})
    details = dict(date=target, strategy="demo", total_stocks=1, picks=[], metadata={})
    for filename, data in (("summary", summary), ("demo", details)):
        (selection / f"{filename}.json").write_text(json.dumps(data), "utf-8")
    monkeypatch.setattr(selection_evidence, "load_strategies_config", lambda: {"demo": {}})
    monkeypatch.setattr(selection_evidence, "create_strategy_from_definition", lambda *a, **kw: None)
    monkeypatch.setattr(_module, "ROOT", tmp_path)
    monkeypatch.setattr(_module, "ARTIFACTS", tmp_path / "daily")
    monkeypatch.setattr(_module, "output_dir", lambda _: out)
    monkeypatch.setattr(_module, "shanghai_now", lambda: now)
    monkeypatch.setattr(research_pipeline, "shanghai_now", lambda: now)
    monkeypatch.setattr(sys, "argv", ["run_daily.py", "--date", target])
    save_state(_module.state_path(day), dict(target_date=target, events=[], stages={
        "selection": {"status": "ok"},
        "freeze_inputs": {"status": "ok", "data_root": str(frozen), "includes_0amv": False}}))
    assert _module.main() == 0
    state = load_state(_module.state_path(day), day)
    assert state["status"] == "report_ready"
    assert state["stages"]["feishu"] == {"status": "pending", "confirmed": 0, "parts": 2}
    assert "0AMV 缺失" in (out / "feishu_reasons-1.txt").read_text("utf-8")
    assert not (out / "feishu_receipts.json").exists()


@pytest.mark.parametrize("allow,failed,expected", [
    (False, ["active_market_value"], 1),
    (True, ["active_market_value"], 0),
    (True, ["active_market_value", "kline"], 1),
])
def test_sync_only_allows_optional_active_market_failure(tmp_path, monkeypatch, allow, failed, expected):
    import argparse
    from types import SimpleNamespace
    from mytrading.cli.data_sync import add_sync_args, run_sync
    from mytrading.market_data import scheduler

    parser = argparse.ArgumentParser()
    add_sync_args(parser.add_subparsers())
    argv = ["sync", "--daily", "--data-root", str(tmp_path)]
    if allow:
        argv.append("--allow-active-market-failure")
    report = SimpleNamespace(summary=lambda: "Sync Report",
                             results=[SimpleNamespace(task=k, success=False) for k in failed])
    monkeypatch.setattr(scheduler, "run_sync", lambda *args: report)
    assert run_sync(parser.parse_args(argv)) == expected


def test_partial_daily_sync_selects_only_verified_bars(tmp_path, monkeypatch):
    import sys
    import subprocess
    import research_pipeline
    import selection_evidence
    from mytrading.market_data.paths import MarketDataPaths

    day = dt.date(2026, 12, 17)
    paths = MarketDataPaths(tmp_path / "data")
    snapshot = paths.mktcap_snapshot_path(yyyymmdd="20261215")
    snapshot.parent.mkdir(parents=True)
    codes = [f"{i:06}" for i in range(1, 101)]
    snapshot.write_text("code,name,mktcap\n" + "".join(f"{c},甲,6000000000\n" for c in codes), "utf-8")
    paths.failed_stocks_path.parent.mkdir(parents=True)
    paths.failed_stocks_path.write_text("000100\n")
    (paths.data_root / "failed_stocks.txt").write_text("# retry\n000100\n")
    bars = paths.kline_day_dir / "qfq"
    bars.mkdir(parents=True)
    for code in codes + ["000101"]:
        (bars / f"{code}.csv").write_text("date,close\n2026-12-17,10\n")
    out = tmp_path / "sync"
    monkeypatch.setattr(_module, "ROOT", tmp_path)
    monkeypatch.setattr(_module, "ARTIFACTS", tmp_path / "daily")
    monkeypatch.setattr(_module, "shanghai_now", lambda: dt.datetime(2026, 12, 17, 18))
    monkeypatch.setattr(research_pipeline, "shanghai_now", _module.shanghai_now)
    monkeypatch.setattr(_module, "output_dir", lambda _: out)
    monkeypatch.setattr(sys, "argv", ["run_daily.py", "--data-root", str(paths.data_root), "--date", str(day)])
    monkeypatch.setattr(selection_evidence, "load_strategies_config", lambda: {"demo": {}})
    monkeypatch.setattr(selection_evidence, "create_strategy_from_definition", lambda *a, **kw: None)

    def command(args, **kwargs):
        if "sync" in args:
            return subprocess.CompletedProcess(args, 1, "Sync Report: 3/4 tasks succeeded, 1 failed\n"
                "  [OK] mktcap: date=20261215\n  [FAILED] kline: total=100 ok=99 updated=99 failed=1\n"
                "  [OK] index: 7/7 indices\n  [OK] active_market_value: done\n", "")
        if "select" in args:
            frozen = MarketDataPaths(Path(args[args.index("--data-root") + 1]))
            assert sorted(p.stem for p in (frozen.kline_day_dir / "qfq").glob("*.csv")) == codes[:-1]
            root = tmp_path / "artifacts/selection/20261217"
            root.mkdir(parents=True)
            base = dict(date=str(day), total_stocks=99)
            (root / "summary.json").write_text(json.dumps(dict(**base, strategies={"demo": {
                "picks_count": 0, "metadata": {}}})))
            (root / "demo.json").write_text(json.dumps(dict(**base, strategy="demo", picks=[], metadata={})))
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(_module.subprocess, "run", command)
    assert _module.main() == 0
    assert paths.failed_stocks_path.read_text() == "000100\n"
    assert (bars / "000100.csv").exists()
    note = (out / "run_report.md").read_text("utf-8")
    assert "000100" in note and "99/100" in note and "2026-12-15" in note
    record = load_state(_module.state_path(day), day)["stages"]["sync"]
    (bars / "000001.csv").write_text("date,close\n2026-12-16,10\n")
    with pytest.raises(ValueError, match="000001"):
        _module.verified_pool(day, paths.data_root, record)
    paths.failed_stocks_path.write_text("000099\n")
    with pytest.raises(ValueError, match="清单"):
        _module.verified_pool(day, paths.data_root, record)


@pytest.mark.parametrize("total,failed,index_status", [(1000, 50, "OK"), (1000, 1, "FAILED")])
def test_daily_blocks_large_gaps_or_failed_index(tmp_path, total, failed, index_status):
    record = dict(returncode=1, stdout_tail=(
        "  [OK] mktcap: date=20261217\n"
        f"  [FAILED] kline: total={total} ok={total-failed} updated=0 failed={failed}\n"
        f"  [{index_status}] index: result\n  [OK] active_market_value: done\n"))
    with pytest.raises(ValueError, match="覆盖不足|必需任务失败|失败数达到门槛"):
        _module.verified_pool(dt.date(2026, 12, 17), tmp_path, record)
