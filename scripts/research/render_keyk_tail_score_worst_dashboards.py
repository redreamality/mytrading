from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blend_keyk_reclaim2_filtered_tail as blend_tail
import render_keyk_tail_worst_window_dashboards as base_render

from mytrading.backtest.trade_dashboard import generate_trade_dashboard


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    worst = base_render._read_worst(Path(args.worst_windows), _items(args.variants), args.windows_per_variant)
    trades = _attach_scores(base_render._read_tail_trades(Path(args.tail_trades)), Path(args.scores))
    rows = _render_dashboards(worst, trades, out_dir, args)
    base_render._write_csv(out_dir / "index.csv", rows)
    _write_index(out_dir / "index.html", rows)
    print(json.dumps({"out_dir": str(out_dir), "dashboards": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Render dashboards for score-guarded tail worst windows.")
    p.add_argument("--worst-windows", default="artifacts/backtest/keyk_tail_score_grid/worst_windows.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--scores", default="artifacts/research/keyk_signal_score_distribution/scores.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_score_worst_dashboards")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--variants", default="score_lte32_w10,score_lte28_w10")
    p.add_argument("--windows-per-variant", type=int, default=5)
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--pre-days", type=int, default=25)
    p.add_argument("--post-days", type=int, default=20)
    return p.parse_args()


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _attach_scores(trades: list[dict[str, Any]], score_path: Path) -> list[dict[str, Any]]:
    score_map = _score_map(score_path)
    out = []
    for trade in trades:
        row = dict(trade)
        score = score_map.get((str(row["code"]), str(row["buy_signal_date"])))
        if score is not None:
            row["score"] = score
            row["factor_hits"] = [f"tail_score={score:.2f}"]
        out.append(row)
    return out


def _score_map(path: Path) -> dict[tuple[str, str], float]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return {(r["code"], r["date"]): float(r["score"]) for r in csv.DictReader(f)}


def _render_dashboards(worst, trades, out_dir: Path, args) -> list[dict[str, Any]]:
    rows = []
    for item in worst:
        threshold = _threshold_from_variant(item["variant"])
        selected = _window_trades(trades, item["start"], item["end"], args.max_positions, threshold)
        label = _score_label(threshold)
        stem = f"{item['window']}_{label}"
        report = out_dir / f"{stem}_tail_report.json"
        dashboard = out_dir / f"{stem}_tail_dashboard.html"
        _write_report(report, item, selected, threshold)
        generate_trade_dashboard(
            report_path=report, data_root=Path(args.data_root), output_path=dashboard,
            adjust=args.adjust, pre_days=args.pre_days, post_days=args.post_days,
        )
        rows.append({
            "variant": item["variant"], "window": item["window"], "start": item["start"], "end": item["end"],
            "score_lte": threshold if threshold is not None else "",
            "blend_return": item["total_return"], "blend_drawdown": item["max_drawdown"],
            "tail_trades": len(selected), "tail_avg_return": _avg_return(selected),
            "dashboard": dashboard.name,
        })
    return rows


def _threshold_from_variant(variant: str) -> float | None:
    marker = "score_lte"
    if marker not in variant:
        return None
    tail = variant.split(marker, 1)[1].split("_", 1)[0]
    return float(tail.replace("p", "."))


def _score_label(threshold: float | None) -> str:
    return "score_all" if threshold is None else f"score_lte{str(threshold).rstrip('0').rstrip('.')}"


def _window_trades(trades, start: str, end: str, max_positions: int, threshold: float | None) -> list[dict[str, Any]]:
    start_day, end_day = pd.Timestamp(start).date(), pd.Timestamp(end).date()
    candidates = []
    for trade in trades:
        buy_day = pd.Timestamp(trade["buy_date"]).date()
        score = trade.get("score")
        if start_day <= buy_day <= end_day and (threshold is None or score is not None and float(score) <= threshold):
            candidates.append(trade)
    return blend_tail._accepted_trades(sorted(candidates, key=lambda t: (t["buy_date"], t["code"])), max_positions)


def _avg_return(trades: list[dict[str, Any]]) -> float:
    return float(np.mean([float(t["return"]) for t in trades])) if trades else 0.0


def _write_report(path: Path, item: dict[str, Any], trades: list[dict[str, Any]], threshold: float | None) -> None:
    returns = [float(t["return"]) for t in trades]
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r < 0]
    metrics = {
        "total_return": float(np.mean(returns)) if returns else 0.0,
        "win_rate": len(wins) / len(returns) if returns else 0.0,
        "profit_factor": sum(wins) / abs(sum(losses)) if losses else (999.0 if wins else 0.0),
        "total_trades": len(trades),
        "score_lte": threshold,
    }
    payload = {
        "strategy": f"{item['variant']}_{item['window']}",
        "period": {"start": item["start"], "end": item["end"]},
        "metrics": metrics, "equity_curve": [], "trades": trades,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_index(path: Path, rows: list[dict[str, Any]]) -> None:
    body = "\n".join(
        f"<tr><td>{html.escape(r['variant'])}</td><td>{html.escape(r['window'])}</td><td>{r['score_lte']}</td>"
        f"<td>{r['blend_return']:.2%}</td><td>{r['blend_drawdown']:.2%}</td>"
        f"<td>{r['tail_trades']}</td><td>{r['tail_avg_return']:.2%}</td>"
        f"<td><a href='{html.escape(r['dashboard'])}'>dashboard</a></td></tr>"
        for r in rows
    )
    path.write_text(
        "<!doctype html><meta charset='utf-8'><title>Score Tail Worst Windows</title>"
        "<style>body{font-family:sans-serif;padding:20px}td,th{border:1px solid #ddd;padding:6px}table{border-collapse:collapse}</style>"
        "<h1>Score Tail Worst Windows</h1><table><tr><th>variant</th><th>window</th><th>score <=</th>"
        f"<th>return</th><th>drawdown</th><th>tail trades</th><th>tail avg</th><th>link</th></tr>{body}</table>",
        encoding="utf-8",
    )


if __name__ == "__main__":
    raise SystemExit(main())
