from __future__ import annotations

import argparse
import json
from pathlib import Path

from mytrading.backtest.first_yellow_pullback_dashboard import (
    discover_final_first_yellow_pullback_reports,
    generate_first_yellow_pullback_dashboard,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render all final first-yellow-pullback trades and lifecycle actions."
    )
    parser.add_argument("--report", action="append", default=[])
    parser.add_argument("--artifacts-root", default="artifacts/backtest")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="qfq")
    parser.add_argument(
        "--output",
        default="artifacts/backtest/first_yellow_pullback_all_cases/dashboard.html",
    )
    parser.add_argument("--pre-days", type=int, default=60)
    parser.add_argument("--post-days", type=int, default=5)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    reports = [Path(path) for path in args.report]
    if not reports:
        reports = discover_final_first_yellow_pullback_reports(Path(args.artifacts_root))
    if not reports:
        raise FileNotFoundError("no final first-yellow-pullback reports found")
    output = generate_first_yellow_pullback_dashboard(
        report_paths=reports,
        data_root=Path(args.data_root),
        output_path=Path(args.output),
        adjust=args.adjust,
        pre_days=args.pre_days,
        post_days=args.post_days,
    )
    print(
        json.dumps(
            {
                "dashboard": str(output.resolve()),
                "reports": len(reports),
                "bytes": output.stat().st_size,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
