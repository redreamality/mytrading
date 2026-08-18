from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


DEFAULT_BASELINES = (
    "artifacts/backtest/first_yellow_pullback_bull_interpolation_v1/dev/portfolio/summary.json",
    "artifacts/backtest/first_yellow_pullback_bull_interpolation_v1/validation/portfolio/summary.json",
    "artifacts/backtest/first_yellow_pullback_postselection_v1/postselection/portfolio/summary.json",
)


def build_window_comparison(
    current: dict,
    baselines: list[dict],
    profile: str,
) -> list[dict]:
    previous = {
        row["window"]: row
        for payload in baselines
        for row in payload["windows"]
        if row["profile"] == profile
    }
    return [
        _comparison_row(row, previous[row["window"]])
        for row in current["windows"]
        if row["profile"] == profile
    ]


def _comparison_row(current: dict, previous: dict) -> dict:
    return {
        "window": current["window"],
        "regime": current.get("regime", ""),
        "old_sharpe": previous["sharpe_ratio"],
        "new_sharpe": current["sharpe_ratio"],
        "sharpe_delta": _delta(current, previous, "sharpe_ratio"),
        "old_return": previous["total_return"],
        "new_return": current["total_return"],
        "return_delta": _delta(current, previous, "total_return"),
        "old_drawdown": previous["max_drawdown"],
        "new_drawdown": current["max_drawdown"],
        "drawdown_delta": _delta(current, previous, "max_drawdown"),
        "old_trades": previous["total_trades"],
        "new_trades": current["total_trades"],
    }


def _delta(current: dict, previous: dict, key: str) -> float:
    return round(float(current[key]) - float(previous[key]), 12)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare the yellow-stop rerun with its fixed baseline.")
    parser.add_argument(
        "--current",
        default="artifacts/backtest/first_yellow_pullback_yellow2_v1/all/portfolio/summary.json",
    )
    parser.add_argument("--baseline", action="append", default=[])
    parser.add_argument("--profile", default="bull550_bear15_white1")
    parser.add_argument(
        "--output",
        default=(
            "artifacts/backtest/first_yellow_pullback_yellow2_v1/all/portfolio/"
            "yellow-stop-window-comparison.csv"
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    baseline_paths = args.baseline or list(DEFAULT_BASELINES)
    current = json.loads(Path(args.current).read_text(encoding="utf-8"))
    baselines = [json.loads(Path(path).read_text(encoding="utf-8")) for path in baseline_paths]
    rows = build_window_comparison(current, baselines, args.profile)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({"output": str(output.resolve()), "windows": len(rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
