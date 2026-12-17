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
