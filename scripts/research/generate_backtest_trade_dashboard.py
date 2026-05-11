from __future__ import annotations

import argparse
from pathlib import Path

from mytrading.backtest.trade_dashboard import generate_trade_dashboard


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a single-page backtest trade dashboard.")
    parser.add_argument("--report", required=True)
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="qfq")
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-cases", type=int)
    parser.add_argument("--pre-days", type=int, default=25)
    parser.add_argument("--post-days", type=int, default=5)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output = generate_trade_dashboard(
        report_path=Path(args.report),
        data_root=Path(args.data_root),
        output_path=Path(args.output),
        adjust=args.adjust,
        pre_days=args.pre_days,
        post_days=args.post_days,
        max_cases=args.max_cases,
    )
    print(f"Generated trade dashboard: {output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
