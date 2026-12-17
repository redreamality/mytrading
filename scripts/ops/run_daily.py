#!/usr/bin/env python
"""Deterministic close-runner with dated checkpoints.

The scheduler only needs to invoke this file. Network work and stage recovery
remain in Python so a model restart cannot change the workflow.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "artifacts" / "automation" / "daily"
sys.path.insert(0, str(ROOT / "scripts" / "research"))
from daily_records import output_dir, require, shanghai_now
from research_pipeline import run
from selection_evidence import prepare


def parse_day(value: str) -> dt.date:
    if value == "today":
        return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    return dt.date.fromisoformat(value.replace("/", "-"))


def target_day(value: str | None) -> dt.date:
    day = parse_day(value or "today")
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    if value is None and day == now.date() and now.hour < 17:
        day -= dt.timedelta(days=1)
    while day.weekday() >= 5:
        day -= dt.timedelta(days=1)
    return day


def state_path(day: dt.date) -> Path:
    return ARTIFACTS / day.strftime("%Y%m%d") / "state.json"


def load_state(path: Path, day: dt.date) -> dict:
    if not path.exists():
        return {"target_date": day.isoformat(), "stages": {}, "events": []}
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("target_date") != day.isoformat():
        raise RuntimeError(f"checkpoint date mismatch: {state.get('target_date')} != {day}")
    return state


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def acquire_lock(day: dt.date) -> tuple[Path, int]:
    lock = state_path(day).with_name("run.lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise RuntimeError(f"daily run already active: {lock}") from exc
    os.write(fd, f"pid={os.getpid()}\n".encode())
    return lock, fd


def run_command(state: dict, path: Path, stage: str, args: list[str], *, allow_failure: bool = False) -> None:
    if state["stages"].get(stage, {}).get("status") == "ok":
        return
    started = time.time()
    state["events"].append({"stage": stage, "status": "started", "at": dt.datetime.now(dt.timezone.utc).isoformat()})
    save_state(path, state)
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, encoding="utf-8",
                            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    record = {"status": "ok" if result.returncode == 0 else "failed",
              "returncode": result.returncode, "seconds": round(time.time() - started, 2),
              "command": args, "stdout_tail": result.stdout[-3000:], "stderr_tail": result.stderr[-3000:]}
    state["stages"][stage] = record
    state["events"].append({"stage": stage, **record, "at": dt.datetime.now(dt.timezone.utc).isoformat()})
    save_state(path, state)
    if result.returncode and not allow_failure:
        raise RuntimeError(f"stage {stage} failed ({result.returncode})")


def freeze_inputs(day: dt.date, data_root: Path, *, include_active: bool) -> Path:
    destination = data_root / "selection_inputs" / day.strftime("%Y%m%d")
    destination.mkdir(parents=True, exist_ok=True)
    for source in (file for folder in ("kline", "index", "snapshots", "active_market_value")
                   for file in (data_root / folder).rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(data_root)
        if relative.parts[0] == "snapshots" and source.name != f"mktcap_{day:%Y%m%d}.csv":
            continue
        if relative.parts[0] == "kline" and len(relative.parts) > 2 and relative.parts[2:4] != ("day", "qfq"):
            continue
        if not include_active and relative.parts[:1] == ("active_market_value",):
            continue
        target = destination / relative
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return destination


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="YYYY-MM-DD，默认上海当日")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--send", action="store_true", help="研究通过后按回执发送飞书")
    args = parser.parse_args()
    day = parse_day(args.date or "today")
    path = state_path(day)
    target = day.isoformat()
    out = output_dir(target)
    if args.dry_run:
        result = (run(target, out, "all", dry_run=True) if (out / "selection_verification.json").exists()
                  else {"target_date": target, "checkpoint": str(path), "dry_run": True})
        print(json.dumps(result, ensure_ascii=False))
        return 0
    now = shanghai_now()
    require(day == now.date() and (day.weekday() >= 5 or now.hour >= 15), "仅支持上海当日收盘后运行")
    state = load_state(path, day)
    lock, fd = acquire_lock(day)
    try:
        state["status"] = "running"
        save_state(path, state)
        if day.weekday() < 5 and not (out / "feishu_receipts.json").exists():
            select(day, state, path, args, out)
        summary = run(target, out, "all", deliver=args.send, closed=day.weekday() >= 5)
        state["stages"]["research"] = {"status": "ok", "count": summary["researched"]}
        state["stages"]["report"] = {"status": "ok", "path": str(out / "run_report.md")}
        state["stages"]["feishu"] = {"status": "ok" if summary["notification_complete"] else "pending",
                                     "confirmed": summary["confirmed_parts"], "parts": summary["parts"]}
        state["status"] = "complete" if summary["task_complete"] else "report_ready"
        save_state(path, state)
        print(json.dumps({**summary, "status": state["status"], "checkpoint": str(path)}, ensure_ascii=False))
        return 0
    except Exception as exc:
        state["status"] = "failed"
        state["events"].append({"status": "failed", "at": shanghai_now().isoformat(), "error": str(exc)})
        save_state(path, state)
        raise
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)


def select(day, state, path, args, out):
    prior = state["stages"].get("freeze_inputs")
    if prior:
        frozen, active_ok = Path(prior["data_root"]), prior["includes_0amv"]
        require(frozen.is_dir(), "冻结输入已丢失")
    else:
        py = ["uv", "run", "python", "-m", "mytrading"]
        run_command(state, path, "sync", py + ["data", "sync", "--daily", "--end", day.isoformat(),
                                                  "--workers", str(args.workers), "--allow-active-market-failure",
                                                  "--data-root", args.data_root])
        run_command(state, path, "active_market", py + ["data", "fetch-active-market", "--data-root", args.data_root],
                    allow_failure=True)
        active_path = Path(args.data_root) / "active_market_value" / "0amv_daily.csv"
        active_ok = False
        if active_path.exists():
            import pandas as pd
            active_ok = str(pd.read_csv(active_path, encoding="utf-8-sig")["date"].max()) == day.isoformat()
        failed = Path(args.data_root) / "meta" / "failed_stocks.txt"
        require(not failed.exists() or not failed.read_text("utf-8-sig").strip(), "失败股票清单非空")
        frozen = freeze_inputs(day, Path(args.data_root).resolve(), include_active=active_ok)
        require(active_ok or not (frozen / "active_market_value").exists(), "隔离输入存在旧 0AMV")
        state["stages"]["freeze_inputs"] = {"status": "ok", "data_root": str(frozen),
                                               "includes_0amv": active_ok}
        save_state(path, state)
    selection_root = ROOT / "artifacts" / "selection"
    run_command(state, path, "selection", ["uv", "run", "python", "-m", "mytrading", "select",
                "--date", day.isoformat(), "--data-root", str(frozen), "--output", str(selection_root)])
    prepare(out, day.isoformat(), frozen, selection_root, not active_ok)


if __name__ == "__main__":
    sys.exit(main())
