from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import keyk_filtered_signal_exit_model as model

from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import normalize_input_dates
from mytrading.backtest.trade_dashboard import generate_trade_dashboard
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = normalize_input_dates(
        load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust, limit=args.limit or None)
    )
    days = collect_trading_days(data, parse_date(args.start), parse_date(args.end))
    entries = pd.read_csv(args.entries, dtype={"code": str}, encoding="utf-8-sig")
    filtered = model.filtered_signal_entries(entries)
    specs = model.parse_specs(args.exit_specs)
    trades = model.simulate_matrix(filtered, data, days, specs)
    summary = model.summary_rows(trades)
    scoped_summary = model.scoped_summary_rows(trades)
    _write_csv(out_dir / "trades.csv", trades)
    _write_csv(out_dir / "summary.csv", summary)
    _write_csv(out_dir / "summary_by_scope.csv", scoped_summary)
    payload = {
        "generated_at": datetime.now().isoformat(),
        "args": vars(args),
        "summary": summary,
        "summary_by_scope": scoped_summary,
    }
    _write_json(out_dir / "summary.json", payload)
    _write_readme(out_dir, summary)
    _write_recommendation(out_dir, scoped_summary)
    if summary:
        best = max(summary, key=model.rank_key)
        _write_report(out_dir, best["variant"], trades, args)
    result = {"out_dir": str(out_dir), "events": len(filtered), "variants": len(specs)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Test exit variants for key_k signals filtered by reclaim2.")
    p.add_argument("--output", default="artifacts/research/keyk_filtered_signal_exit_matrix")
    p.add_argument("--entries", default="artifacts/backtest/keyk_entry_confirmation_matrix_2020_2026_selected/entries.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--start", default="2020-01-01")
    p.add_argument("--end", default="2026-05-08")
    p.add_argument("--exit-specs", default=model.DEFAULT_SPECS)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--dashboard-max-cases", type=int, default=80)
    return p.parse_args()


def _write_report(out_dir: Path, variant: str, trades: list[dict[str, Any]], args: argparse.Namespace) -> None:
    rows = [r for r in trades if r["variant"] == variant]
    metrics = next(r for r in model.summary_rows(rows) if r["variant"] == variant)
    payload = {
        "strategy": f"filtered_signal_{variant}",
        "period": {"start": args.start, "end": args.end},
        "metrics": metrics,
        "equity_curve": [],
        "trades": rows,
    }
    report = out_dir / f"{variant}_report.json"
    _write_json(report, payload)
    generate_trade_dashboard(
        report_path=report,
        data_root=Path(args.data_root),
        output_path=out_dir / f"{variant}_dashboard.html",
        adjust=args.adjust,
        pre_days=25,
        post_days=20,
        max_cases=args.dashboard_max_cases,
    )


def _write_readme(out_dir: Path, summary: list[dict[str, Any]]) -> None:
    lines = ["# KeyK Filtered Signal Exit Matrix", "", "Sorted by profit_factor, payoff_ratio, avg_return.", ""]
    lines.extend(pd.DataFrame(summary).to_markdown(index=False).splitlines())
    (out_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")


def _write_recommendation(out_dir: Path, scoped: list[dict[str, Any]]) -> None:
    all_time120 = _pick(scoped, "all_2020_2026", "time120")
    pre_time120 = _pick(scoped, "pre_2025_2020_2024", "time120")
    pre_time30 = _pick(scoped, "pre_2025_2020_2024", "time30")
    pre_stop = _pick(scoped, "pre_2025_2020_2024", "stop5_time120")
    lines = [
        "# KeyK Filtered Signal Exit Recommendation",
        "",
        "## Decision",
        "",
        "- `reclaim2` 过滤掉的 key_k 信号不适合沿用当前短生命周期/紧止损。",
        "- 若要探索这批信号，只能作为小权重右尾仓，优先测试 `time120`。",
        "- 不建议把 `stop5` 或 20%-30% 止盈作为这批信号的默认退出；它们会过早切断右尾。",
        "",
        "## Evidence",
        "",
        _line("all 2020-2026 time120", all_time120),
        _line("pre-2025 2020-2024 time120", pre_time120),
        _line("pre-2025 2020-2024 time30", pre_time30),
        _line("pre-2025 2020-2024 stop5_time120", pre_stop),
        "",
        "## Risk",
        "",
        "- `time120` 的 PF 最高，但最差单笔约 -38%，必须配组合权重上限和后续风控研究。",
        "- 这仍是事件级研究，不等于已经通过组合资金曲线验证。",
    ]
    (out_dir / "recommendation.md").write_text("\n".join(lines), encoding="utf-8")


def _pick(rows: list[dict[str, Any]], scope: str, variant: str) -> dict[str, Any]:
    return next(r for r in rows if r["scope"] == scope and r["variant"] == variant)


def _line(label: str, row: dict[str, Any]) -> str:
    return (
        f"- {label}: PF {row['profit_factor']:.2f}, payoff {row['payoff_ratio']:.2f}, "
        f"avg {row['avg_return']:.2%}, win {row['win_rate']:.1%}, worst {row['worst_return']:.1%}."
    )


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
