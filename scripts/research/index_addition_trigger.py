"""在指定日期触发指数调入研究扫描。"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

DEFAULT_TRIGGER_DATES = ("2025-12-15",)
SCAN_SCRIPTS = ("index_addition_current_scan.py", "index_addition_csindex_current_scan.py")


def normalize_run_date(value: str) -> str:
    if value.lower() == "today":
        return dt.date.today().isoformat()
    return dt.datetime.strptime(value, "%Y-%m-%d").date().isoformat()


def should_run(run_date: str, trigger_dates: list[str], *, force: bool = False) -> bool:
    return force or run_date in set(trigger_dates)


def run_scans(*, target_date: str, script_dir: Path) -> None:
    for script_name in SCAN_SCRIPTS:
        script = script_dir / script_name
        subprocess.run([sys.executable, str(script), "--target-date", target_date], check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-date", default="today")
    parser.add_argument("--target-date", default="2025-12-15")
    parser.add_argument("--trigger-date", action="append", default=[])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    run_date = normalize_run_date(args.run_date)
    trigger_dates = args.trigger_date or list(DEFAULT_TRIGGER_DATES)
    if not should_run(run_date, trigger_dates, force=bool(args.force)):
        print(f"skip index-addition research: run_date={run_date}, triggers={trigger_dates}")
        return 0

    print(f"run index-addition research: run_date={run_date}, target_date={args.target_date}")
    run_scans(target_date=args.target_date, script_dir=Path(__file__).resolve().parent)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
