from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_keyk_big_bullish_regime as regime
import blend_keyk_tail_guard_matrix as tail_guard
import run_keyk_big_bullish_feature_matrix as feature_matrix


DEFAULT_VARIANT = "cashbaseguard_amount_lte33_if_zz500_ret60_ge5_d10_g3_zz500_ret60_ge0_tail10_add8_boost5_base25"
OFFENSIVE_VARIANT = "cashbaseguard_amount_lte33_if_zz500_ret60_ge5_d10_g3_zz500_ret60_ge0_tail10_add8_boost5_base35"
BASE_VARIANTS = (DEFAULT_VARIANT, OFFENSIVE_VARIANT)
RULES = tuple(item for item in regime.RULES if item[0] != "none")


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = _read_rows(Path(args.summary))
    by_key = {(row["variant"], row["window"]): row for row in rows}
    base = [row for row in rows if row["variant"] == args.default_variant]
    index_data = {code: regime._read_index(Path(args.data_root) / "index" / f"{code}.csv") for code in regime.INDEX_CODES}
    enriched = [regime._enrich(row, index_data) for row in base]
    switched = []
    diagnostics = []
    switched.extend(_reference_rows(rows, args.default_variant, args.offensive_variant))
    for rule, tokens in _rules(args.rules):
        selected, diag = _switch_rows(enriched, by_key, args.default_variant, args.offensive_variant, rule, tokens)
        switched.extend(selected)
        diagnostics.append(diag)
    _write_outputs(out_dir, switched, diagnostics, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(switched), "rules": len(diagnostics)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Window-start regime switch between default and offensive cond-guard weights.")
    p.add_argument("--summary", default="artifacts/backtest/keyk_tail_addon_boost_base_cash_cond_guard_matrix/summary.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_cond_guard_offensive_switch")
    p.add_argument("--data-root", default="data")
    p.add_argument("--default-variant", default=DEFAULT_VARIANT)
    p.add_argument("--offensive-variant", default=OFFENSIVE_VARIANT)
    p.add_argument("--rules", default="all")
    return p.parse_args()


def _read_rows(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [_typed(row) for row in csv.DictReader(f)]


def _typed(row: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = dict(row)
    for key in ("total_return", "max_drawdown", "sharpe_ratio"):
        out[key] = float(row[key])
    out["total_trades"] = int(float(row["total_trades"]))
    return out


def _rules(raw: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
    if raw == "all":
        return RULES
    names = {item.strip() for item in raw.split(",") if item.strip()}
    return tuple((name, tokens) for name, tokens in RULES if name in names)


def _reference_rows(rows: list[dict[str, Any]], default_variant: str, offensive_variant: str) -> list[dict[str, Any]]:
    selected = []
    for source, name in ((default_variant, "switch_ref_default"), (offensive_variant, "switch_ref_offensive")):
        selected.extend({**row, "variant": name, "switch_rule": "reference", "chosen_variant": source} for row in rows if row["variant"] == source)
    return selected


def _switch_rows(enriched_base, by_key, default_variant: str, offensive_variant: str, rule: str, tokens: tuple[str, ...]):
    variant = f"offsw_{rule}"
    rows = []
    offensive_count = 0
    offensive_losses = 0
    offensive_wins = 0
    for base in sorted(enriched_base, key=lambda row: row["window"]):
        use_offensive = regime._passes(base, tokens)
        source = offensive_variant if use_offensive else default_variant
        row = dict(by_key[(source, base["window"])])
        row.update({"variant": variant, "switch_rule": rule, "chosen_variant": source})
        rows.append(row)
        if use_offensive:
            offensive_count += 1
            offensive_losses += int(float(row["total_return"]) < 0)
            offensive_wins += int(float(row["total_return"]) > 0)
    return rows, {
        "variant": variant,
        "rule": rule,
        "offensive_windows": offensive_count,
        "windows": len(rows),
        "offensive_positive_windows": offensive_wins,
        "offensive_loss_windows": offensive_losses,
    }


def _yearly_aggregates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for year in sorted({str(row["start"])[:4] for row in rows}):
        subset = [row for row in rows if str(row["start"]).startswith(year)]
        out.extend({"scope": f"start_year_{year}", **row} for row in feature_matrix._aggregate(subset))
    return out


def _write_outputs(out_dir: Path, rows, diagnostics, args) -> None:
    scoped = tail_guard._scoped_aggregates(rows)
    yearly = _yearly_aggregates(rows)
    feature_matrix._write_csv(out_dir / "summary.csv", rows)
    feature_matrix._write_csv(out_dir / "scope_summary.csv", scoped)
    feature_matrix._write_csv(out_dir / "year_summary.csv", yearly)
    feature_matrix._write_csv(out_dir / "worst_windows.csv", tail_guard._worst_rows(rows))
    feature_matrix._write_csv(out_dir / "switch_diagnostics.csv", diagnostics)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "rows": len(rows)}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", scoped, diagnostics)


def _write_readme(path: Path, scoped, diagnostics) -> None:
    df = pd.DataFrame(scoped)
    clean = df[df["scope"].eq("clean_pre_2025")].sort_values(["window_profit_factor", "avg_return"], ascending=False)
    lines = ["# KeyK Cond Guard Offensive Switch", "", "## Best Clean Pre-2025", ""]
    lines.extend(clean.head(15).to_markdown(index=False).splitlines())
    lines.extend(["", "## Switch Diagnostics", ""])
    lines.extend(pd.DataFrame(diagnostics).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
