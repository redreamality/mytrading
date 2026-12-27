from __future__ import annotations

import argparse
import json
from pathlib import Path

from daily_records import output_dir, stamp_for
from research_pipeline import run


def main():
    parser = argparse.ArgumentParser(description="逐股研究、报告和飞书分片回执")
    parser.add_argument("action", choices=["research", "report", "messages", "validate", "send", "all"])
    parser.add_argument("--date", required=True, help="上海交易日 YYYY-MM-DD")
    parser.add_argument("--out", type=Path, help="当日证据和报告目录")
    parser.add_argument("--research-dir", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="仅用本地材料回放，不写入、不发送")
    parser.add_argument("--send", action="store_true", help="all 完成后发送")
    args = parser.parse_args()
    stamp_for(args.date)
    if args.send and args.action != "all":
        parser.error("--send 仅用于 all")
    out = args.out or output_dir(args.date)
    if (args.send or args.action == "send") and not args.dry_run and out.resolve() != output_dir(args.date).resolve():
        parser.error("正式发送只能使用当日标准目录，以免绕过已有回执")
    result = run(args.date, out, args.action, research_dir=args.research_dir, dry_run=args.dry_run,
                 deliver=args.send or args.action == "send")
    print(json.dumps(result, ensure_ascii=False))
    if args.action == "validate" and any(r["status"] in ("unknown", "in_flight", "explicit_failure")
                                         for r in result["results"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
