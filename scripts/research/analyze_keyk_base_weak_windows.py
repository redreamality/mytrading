from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

import run_keyk_big_bullish_feature_matrix as feature_matrix


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    losses = pd.read_csv(args.loss_components, encoding="utf-8-sig")
    summary = pd.read_csv(args.base_summary, encoding="utf-8-sig")
    legs = pd.read_csv(args.base_legs, encoding="utf-8-sig")
    rows = _audit_rows(losses, summary, legs, args)
    leg_summary = _leg_summary(rows)
    feature_matrix._write_csv(out_dir / "base_weak_windows.csv", rows)
    feature_matrix._write_csv(out_dir / "leg_drag_summary.csv", leg_summary)
    _write_summary(out_dir, args, rows, leg_summary)
    print(json.dumps({"out_dir": str(out_dir), "windows": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Audit key/big leg drag inside addboost base weak windows.")
    p.add_argument("--loss-components", default="artifacts/backtest/keyk_tail_addon_boost_loss_audit/loss_window_components.csv")
    p.add_argument("--base-summary", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/summary.csv")
    p.add_argument("--base-legs", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/legs.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_base_weak_window_audit")
    p.add_argument("--base-variant", default="key_entry_reclaim2_stop5__big_no_stop")
    p.add_argument("--key-variant", default="key_entry_reclaim2")
    p.add_argument("--big-variant", default="big_no_stop")
    p.add_argument("--base-big-weight", type=float, default=0.30)
    return p.parse_args()


def _audit_rows(losses: pd.DataFrame, summary: pd.DataFrame, legs: pd.DataFrame, args) -> list[dict[str, Any]]:
    out = []
    for _, loss in losses.iterrows():
        window = str(loss["window"])
        base = _one(summary, summary["variant"].eq(args.base_variant) & summary["window"].eq(window))
        key = _one(legs, legs["family"].eq("key") & legs["variant"].eq(args.key_variant) & legs["window"].eq(window))
        big = _one(legs, legs["family"].eq("big") & legs["variant"].eq(args.big_variant) & legs["window"].eq(window))
        row = _row(loss, base, key, big, args.base_big_weight)
        out.append(row)
    return sorted(out, key=lambda item: item["candidate_return"])


def _one(frame: pd.DataFrame, mask: pd.Series) -> dict[str, Any]:
    matched = frame[mask]
    if matched.empty:
        return {}
    return matched.iloc[0].to_dict()


def _row(loss, base, key, big, big_weight: float) -> dict[str, Any]:
    key_weight = 1.0 - big_weight
    base_weight = _base_weight(loss)
    key_return, big_return = _num(key.get("total_return")), _num(big.get("total_return"))
    key_contrib = key_return * key_weight * base_weight
    big_contrib = big_return * big_weight * base_weight
    return {
        "window": str(loss["window"]), "start": str(loss["start"]), "end": str(loss["end"]),
        "candidate_return": _num(loss["total_return"]), "candidate_dd": _num(loss["max_drawdown"]),
        "base_return": _num(loss["base_return"]), "base_weighted_contribution": _num(loss["base_weighted_contribution"]),
        "key_return": key_return, "big_return": big_return,
        "key_weighted_contribution": key_contrib, "big_weighted_contribution": big_contrib,
        "base_drag_leg": _drag_leg(key_contrib, big_contrib),
        "key_pf": _num(key.get("profit_factor")), "big_pf": _num(big.get("profit_factor")),
        "key_dd": _num(key.get("max_drawdown")), "big_dd": _num(big.get("max_drawdown")),
        "key_trades": int(float(key.get("total_trades", 0) or 0)), "big_trades": int(float(big.get("total_trades", 0) or 0)),
        "key_avg_trade": _num(key.get("avg_return_per_trade")), "big_avg_trade": _num(big.get("avg_return_per_trade")),
        "tail_addon_boost_offset": _num(loss["tail_weighted_contribution"]) + _num(loss["addon_weighted_contribution"]) + _num(loss["boost_weighted_contribution"]),
        "base_summary_return": _num(base.get("total_return")),
    }


def _base_weight(loss) -> float:
    base_return = _num(loss["base_return"])
    if base_return == 0:
        return 0.0
    return _num(loss["base_weighted_contribution"]) / base_return


def _drag_leg(key_contrib: float, big_contrib: float) -> str:
    if key_contrib < 0 and big_contrib < 0:
        return "both"
    if key_contrib < big_contrib:
        return "key"
    if big_contrib < key_contrib:
        return "big"
    return "flat"


def _leg_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for leg in ("key", "big", "both"):
        subset = [row for row in rows if row["base_drag_leg"] == leg]
        out.append({
            "base_drag_leg": leg, "windows": len(subset),
            "avg_candidate_return": _avg([row["candidate_return"] for row in subset]),
            "worst_candidate_return": min([row["candidate_return"] for row in subset], default=0.0),
            "avg_tail_offset": _avg([row["tail_addon_boost_offset"] for row in subset]),
        })
    return out


def _avg(values: list[float]) -> float:
    return float(sum(values) / len(values)) if values else 0.0


def _num(value: Any) -> float:
    return float(value) if value not in (None, "") and not pd.isna(value) else 0.0


def _write_summary(out_dir: Path, args, rows, leg_summary) -> None:
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "windows": len(rows), "leg_summary": leg_summary}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    counts = {row["base_drag_leg"]: row["windows"] for row in leg_summary}
    lines = ["# KeyK Base Weak Window Audit", "", "## Diagnosis", ""]
    lines.append(f"- Audited loss windows: {len(rows)}.")
    lines.append("- Base drag leg counts: " + ", ".join(f"{key}={value}" for key, value in counts.items()) + ".")
    if counts.get("both", 0) >= max(counts.get("key", 0), counts.get("big", 0)):
        lines.append("- Weak windows are broad base-regime problems; a single-leg stop is unlikely to be enough.")
    else:
        lines.append("- Weak windows lean toward one base leg; test leg-specific throttles before touching addboost sleeves.")
    lines.extend(["", "## Leg Drag Summary", ""])
    lines.extend(pd.DataFrame(leg_summary).to_markdown(index=False).splitlines())
    lines.extend(["", "## Weak Windows", ""])
    lines.extend(pd.DataFrame(rows).to_markdown(index=False).splitlines())
    lines.extend(["", "## Files", "", "- base_weak_windows.csv", "- leg_drag_summary.csv"])
    (out_dir / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
