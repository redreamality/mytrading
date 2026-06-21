from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_VARIANTS = ("score_lte32_time120_w10", "score_lte32_time120_w15")
BASE_VARIANT = "scoreexit_base_w0"
TAIL_VARIANT = "time120"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = _read_csv(Path(args.score_summary))
    scores = _score_map(Path(args.scores))
    tail_trades = _scored_tail_trades(Path(args.tail_trades), scores, args.score_lte)
    windows = _weak_windows(summary, args.start_year, DEFAULT_VARIANTS)
    enriched = _attach_tail_context(windows, tail_trades, args.max_positions)
    trades_2021 = [t for t in tail_trades if t["buy_date"].startswith(str(args.start_year))]
    _write_csv(out_dir / "weak_windows.csv", enriched)
    _write_csv(out_dir / "tail_trades_2021.csv", trades_2021)
    _write_csv(out_dir / "tail_trade_summary.csv", _trade_summary(trades_2021))
    _write_readme(out_dir / "README.md", enriched, trades_2021)
    payload = {
        "generated_at": datetime.now().isoformat(),
        "args": vars(args),
        "weak_windows": len(enriched),
        "tail_trades_2021": len(trades_2021),
    }
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out_dir": str(out_dir), **payload}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Analyze KeyK tail weak bucket around 2021.")
    p.add_argument("--score-summary", default="artifacts/backtest/keyk_tail_score_exit_matrix/summary.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_2021_weak_bucket")
    p.add_argument("--start-year", type=int, default=2021)
    p.add_argument("--score-lte", type=float, default=32.0)
    p.add_argument("--max-positions", type=int, default=5)
    return p.parse_args()


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _score_map(path: Path) -> dict[tuple[str, str], float]:
    return {(r["code"], r["date"]): float(r["score"]) for r in _read_csv(path)}


def _scored_tail_trades(path: Path, scores: dict[tuple[str, str], float], score_lte: float) -> list[dict[str, Any]]:
    rows = []
    for row in _read_csv(path):
        if row["variant"] != TAIL_VARIANT:
            continue
        score = scores.get((row["code"], row["buy_signal_date"]))
        if score is None or score > score_lte:
            continue
        rows.append({
            **row,
            "return": float(row["return"]),
            "holding_days": int(float(row["holding_days"])),
            "score": score,
            "score_bin": _score_bin(score),
            "buy_month": row["buy_date"][:7],
            "loss_flag": float(row["return"]) < 0,
        })
    return rows


def _score_bin(score: float) -> str:
    if score <= 20:
        return "<=20"
    if score <= 24:
        return "20-24"
    if score <= 28:
        return "24-28"
    return "28-32"


def _weak_windows(summary: list[dict[str, str]], start_year: int, variants: tuple[str, ...]) -> list[dict[str, Any]]:
    by_key = {(r["variant"], r["window"]): r for r in summary}
    rows = []
    for variant in variants:
        for row in summary:
            if row["variant"] != variant or not row["start"].startswith(str(start_year)):
                continue
            base = by_key.get((BASE_VARIANT, row["window"]))
            base_return = _float(base, "total_return")
            total_return = float(row["total_return"])
            weight = float(row["tail_weight"])
            rows.append({
                "variant": variant,
                "window": row["window"],
                "start": row["start"],
                "end": row["end"],
                "tail_weight": weight,
                "total_return": total_return,
                "base_return": base_return,
                "tail_delta_return": total_return - base_return,
                "tail_delta_per_10pct": (total_return - base_return) / weight * 0.10 if weight else 0.0,
                "max_drawdown": float(row["max_drawdown"]),
                "base_trades": int(float(row["base_trades"])),
                "tail_trades": int(float(row["tail_trades"])),
            })
    return sorted(rows, key=lambda r: (r["variant"], r["total_return"]))


def _float(row: dict[str, str] | None, key: str) -> float:
    return float(row[key]) if row else 0.0


def _attach_tail_context(windows: list[dict[str, Any]], trades: list[dict[str, Any]], max_positions: int) -> list[dict[str, Any]]:
    out = []
    for row in windows:
        accepted = _accepted([t for t in trades if row["start"] <= t["buy_date"] <= row["end"]], max_positions)
        losses = [t for t in accepted if t["return"] < 0]
        out.append({
            **row,
            "accepted_tail_trades": len(accepted),
            "tail_win_rate": _rate([t["return"] > 0 for t in accepted]),
            "tail_avg_return": _mean([t["return"] for t in accepted]),
            "tail_loss_sum": sum(t["return"] for t in losses),
            "worst_tail_return": min([t["return"] for t in accepted], default=0.0),
            "dominant_buy_month": _mode([t["buy_month"] for t in accepted]),
            "dominant_score_bin": _mode([t["score_bin"] for t in accepted]),
        })
    return out


def _accepted(candidates: list[dict[str, Any]], max_positions: int) -> list[dict[str, Any]]:
    accepted: list[dict[str, Any]] = []
    for trade in sorted(candidates, key=lambda t: (t["buy_date"], t["code"])):
        active = [t for t in accepted if t["buy_date"] <= trade["buy_date"] <= t["sell_date"]]
        if len(active) < max_positions:
            accepted.append(trade)
    return accepted


def _trade_summary(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for field in ("buy_month", "score_bin", "exit_reason"):
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for trade in trades:
            groups[str(trade[field])].append(trade)
        for value, items in sorted(groups.items()):
            rows.append(_summary_row(field, value, items))
    return rows


def _summary_row(field: str, value: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    returns = [i["return"] for i in items]
    losses = [r for r in returns if r < 0]
    return {
        "group_field": field,
        "group_value": value,
        "trades": len(items),
        "win_rate": _rate([r > 0 for r in returns]),
        "avg_return": _mean(returns),
        "loss_sum": sum(losses),
        "worst_return": min(returns),
        "avg_score": _mean([i["score"] for i in items]),
    }


def _rate(vals: list[bool]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def _mean(vals: list[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def _mode(vals: list[str]) -> str:
    if not vals:
        return ""
    return sorted(((vals.count(v), v) for v in set(vals)), reverse=True)[0][1]


def _write_readme(path: Path, windows: list[dict[str, Any]], trades: list[dict[str, Any]]) -> None:
    worst = sorted(windows, key=lambda r: r["total_return"])[:8]
    summary = sorted(_trade_summary(trades), key=lambda r: r["loss_sum"])[:8]
    lines = ["# KeyK Tail 2021 Weak Bucket", "", "## Window Losses", ""]
    lines.extend(_markdown(worst))
    lines.extend(["", "## Tail Loss Concentration", ""])
    lines.extend(_markdown(summary))
    lines.extend(["", "## Interpretation", ""])
    lines.append("- If tail_delta_return is less negative than base_return, the weak bucket is mainly base exposure, not tail sleeve.")
    lines.append("- If a buy_month or score_bin dominates losses, test an explicit no-trade or lower-risk budget rule for that bucket.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _markdown(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return []
    keys = list(rows[0].keys())
    lines = ["| " + " | ".join(keys) + " |", "| " + " | ".join(["---"] * len(keys)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(_fmt(row[k]) for k in keys) + " |")
    return lines


def _fmt(value: Any) -> str:
    return f"{value:.4f}" if isinstance(value, float) else str(value)


if __name__ == "__main__":
    raise SystemExit(main())
