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

from mytrading.backtest.trade_dashboard import generate_trade_dashboard


TAIL_VARIANT = "time120"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    worst = _read_worst(Path(args.worst_windows), _items(args.variants), args.windows_per_variant)
    trades = _read_tail_trades(Path(args.tail_trades))
    rows = _render_dashboards(worst, trades, out_dir, args)
    _write_csv(out_dir / "index.csv", rows)
    _write_index(out_dir / "index.html", rows)
    print(json.dumps({"out_dir": str(out_dir), "dashboards": len({r["dashboard"] for r in rows})}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Render dashboards for tail sleeve worst windows.")
    p.add_argument("--worst-windows", default="artifacts/backtest/keyk_reclaim2_filtered_tail_robustness/worst_windows.csv")
    p.add_argument("--tail-trades", default="artifacts/research/keyk_filtered_signal_exit_matrix/trades.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_reclaim2_filtered_tail_worst_dashboards")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--variants", default="reclaim2_big_tail5,reclaim2_big_tail10,reclaim2_big_tail20")
    p.add_argument("--windows-per-variant", type=int, default=4)
    p.add_argument("--max-positions", type=int, default=5)
    p.add_argument("--pre-days", type=int, default=25)
    p.add_argument("--post-days", type=int, default=20)
    return p.parse_args()


def _items(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _read_worst(path: Path, variants: list[str], per_variant: int) -> list[dict[str, Any]]:
    by_variant: dict[str, list[dict[str, Any]]] = {variant: [] for variant in variants}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["variant"] in by_variant:
                by_variant[row["variant"]].append({**row, "total_return": float(row["total_return"]), "max_drawdown": float(row["max_drawdown"])})
    return [row for variant in variants for row in by_variant[variant][:per_variant]]


def _read_tail_trades(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [_typed_trade(row) for row in csv.DictReader(f) if row["variant"] == TAIL_VARIANT]


def _typed_trade(row: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = dict(row)
    for key in ("buy_price", "sell_price", "return"):
        out[key] = float(row[key])
    out["shares"] = int(float(row.get("shares", 100)))
    out["holding_days"] = int(float(row["holding_days"]))
    return out


def _render_dashboards(worst, trades, out_dir: Path, args) -> list[dict[str, Any]]:
    rows, rendered = [], {}
    for item in worst:
        key = item["window"]
        selected = rendered.get(key)
        if selected is None:
            selected = _window_trades(trades, item["start"], item["end"], args.max_positions)
            report = out_dir / f"{key}_tail_report.json"
            dashboard = out_dir / f"{key}_tail_dashboard.html"
            _write_report(report, key, item, selected)
            generate_trade_dashboard(
                report_path=report, data_root=Path(args.data_root), output_path=dashboard,
                adjust=args.adjust, pre_days=args.pre_days, post_days=args.post_days,
            )
            rendered[key] = selected
        rows.append({
            "variant": item["variant"], "window": key, "start": item["start"], "end": item["end"],
            "blend_return": item["total_return"], "blend_drawdown": item["max_drawdown"],
            "tail_trades": len(selected), "tail_avg_return": _avg_return(selected),
            "dashboard": f"{key}_tail_dashboard.html",
        })
    return rows


def _window_trades(trades, start: str, end: str, max_positions: int) -> list[dict[str, Any]]:
    start_day, end_day = pd.Timestamp(start).date(), pd.Timestamp(end).date()
    candidates = sorted(
        [t for t in trades if start_day <= pd.Timestamp(t["buy_date"]).date() <= end_day],
        key=lambda t: (t["buy_date"], t["code"]),
    )
    return blend_tail._accepted_trades(candidates, max_positions)


def _avg_return(trades: list[dict[str, Any]]) -> float:
    return float(np.mean([float(t["return"]) for t in trades])) if trades else 0.0


def _write_report(path: Path, window: str, item: dict[str, Any], trades: list[dict[str, Any]]) -> None:
    returns = [float(t["return"]) for t in trades]
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r < 0]
    metrics = {
        "total_return": float(np.mean(returns)) if returns else 0.0,
        "win_rate": len(wins) / len(returns) if returns else 0.0,
        "profit_factor": sum(wins) / abs(sum(losses)) if losses else (999.0 if wins else 0.0),
        "total_trades": len(trades),
    }
    payload = {"strategy": f"filtered_tail_{window}", "period": {"start": item["start"], "end": item["end"]}, "metrics": metrics, "equity_curve": [], "trades": trades}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if rows:
        pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


def _write_index(path: Path, rows: list[dict[str, Any]]) -> None:
    body = "\n".join(
        f"<tr><td>{html.escape(r['variant'])}</td><td>{html.escape(r['window'])}</td>"
        f"<td>{r['blend_return']:.2%}</td><td>{r['blend_drawdown']:.2%}</td>"
        f"<td>{r['tail_trades']}</td><td>{r['tail_avg_return']:.2%}</td>"
        f"<td><a href='{html.escape(r['dashboard'])}'>dashboard</a></td></tr>"
        for r in rows
    )
    path.write_text(
        "<!doctype html><meta charset='utf-8'><title>Tail Worst Windows</title>"
        "<style>body{font-family:sans-serif;padding:20px}td,th{border:1px solid #ddd;padding:6px}table{border-collapse:collapse}</style>"
        "<h1>KeyK Tail Worst Windows</h1><table><tr><th>variant</th><th>window</th><th>return</th><th>drawdown</th>"
        f"<th>tail trades</th><th>tail avg</th><th>link</th></tr>{body}</table>",
        encoding="utf-8",
    )


if __name__ == "__main__":
    raise SystemExit(main())
