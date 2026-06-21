from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import run_big_bullish_recipe_blend_matrix as recipe_matrix


UNIFIED_WINDOWS = (
    ("2024H1", "2024-01-01", "2024-06-30"),
    ("2024H2", "2024-07-01", "2024-12-31"),
    ("2025H1", "2025-01-01", "2025-06-30"),
    ("2025H2", "2025-07-01", "2025-12-31"),
    ("2026YTD", "2026-01-01", "2026-05-08"),
)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    recipe_matrix.WINDOWS = UNIFIED_WINDOWS
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    recipes = json.loads(recipe_matrix.RECIPES.read_text(encoding="utf-8"))["recipes"]
    recipes_by_name = {item["name"]: item for item in recipes}
    data = recipe_matrix.normalize_input_dates(
        recipe_matrix.load_kline_data(
            recipe_matrix.MarketDataPaths(Path(args.data_root)),
            adjust=args.adjust,
            limit=(args.limit or None),
        )
    )
    all_days = recipe_matrix.collect_trading_days(
        data,
        recipe_matrix.parse_date(UNIFIED_WINDOWS[0][1]),
        recipe_matrix.parse_date(UNIFIED_WINDOWS[-1][2]),
    )
    run_cache = recipe_matrix._run_recipes(recipes_by_name, data, all_days, args)
    rows = [
        recipe_matrix._blend_row(blend, label, run_cache, args.initial_capital)
        for blend in recipe_matrix.BLENDS
        for label, _, _ in UNIFIED_WINDOWS
    ]
    curves = recipe_matrix._blend_curves(run_cache, args.initial_capital)
    recipe_matrix._write_outputs(out_dir, rows, curves, args)
    print(json.dumps({"out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Blend big_bullish recipes on unified 2024-2026 windows.")
    parser.add_argument("--output", default="artifacts/backtest/big_bullish_recipe_blend_unified")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
