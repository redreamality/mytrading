"""跑 bbi_short_long 在 5 个固定窗口的全市场回测，写 summary.json + 每窗口 json/html。"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mytrading.backtest import BacktestConfig, BacktestEngine, generate_json_report, generate_html_report
from mytrading.backtest.engine_setup import collect_trading_days, parse_date
from mytrading.backtest.signal_cache import build_signal_index, normalize_input_dates
from mytrading.backtest.trade_dashboard import generate_trade_dashboard
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy

WINDOWS = (
    ("2024H1", "2024-01-01", "2024-06-30"),
    ("2024H2", "2024-07-01", "2024-12-31"),
    ("2025H1", "2025-01-01", "2025-06-30"),
    ("2025H2", "2025-07-01", "2025-12-31"),
    ("2026YTD", "2026-01-01", "2026-05-08"),
)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="artifacts/backtest/p2_bbi_short_long_v3")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    data = normalize_input_dates(load_kline_data(
        MarketDataPaths(Path(args.data_root)), adjust="qfq",
        limit=(args.limit or None),
    ))
    print(f"loaded {len(data)} stocks in {time.time()-t0:.1f}s", flush=True)

    cfg = load_strategies_config().get("bbi_short_long", {})
    strategy = get_strategy("bbi_short_long", **cfg.get("params", {}))
    all_days = collect_trading_days(data, parse_date(WINDOWS[0][1]), parse_date(WINDOWS[-1][2]))
    print(f"precomputing signals across {len(all_days)} days...", flush=True)
    t0 = time.time()
    signal_index = build_signal_index(strategy, data, all_days)
    print(f"precompute done in {time.time()-t0:.1f}s", flush=True)

    rows = []
    for label, s, e in WINDOWS:
        t0 = time.time()
        result = BacktestEngine(BacktestConfig()).run(
            strategy, data, s, e, trading_days=all_days, signal_index=signal_index,
        )
        json_p = out_dir / f"bbi_short_long_{label}_{s}_{e}.json"
        html_p = out_dir / f"bbi_short_long_{label}_{s}_{e}.html"
        dash_p = out_dir / f"bbi_short_long_{label}_{s}_{e}_kline.html"
        generate_json_report(
            metrics=result.metrics, strategy_name="bbi_short_long",
            start_date=s, end_date=e,
            trades=[t.to_dict() for t in result.trades],
            equity_curve=result.equity_curve, output_path=json_p,
        )
        generate_html_report(
            metrics=result.metrics, strategy_name="bbi_short_long",
            start_date=s, end_date=e,
            trades=[t.to_dict() for t in result.trades],
            equity_curve=result.equity_curve, output_path=html_p,
        )
        if result.trades:
            generate_trade_dashboard(
                report_path=json_p, data_root=Path("data"), output_path=dash_p,
            )
        m = result.metrics
        rows.append({
            "window": label, "start": s, "end": e,
            "total_return": m.total_return, "annualized_return": m.annualized_return,
            "sharpe_ratio": m.sharpe_ratio, "max_drawdown": m.max_drawdown,
            "win_rate": m.win_rate, "total_trades": m.total_trades,
            "profit_factor": m.profit_factor, "avg_holding_days": m.avg_holding_days,
            "json_path": json_p.name, "html_path": html_p.name,
            "kline_path": dash_p.name if result.trades else None,
        })
        print(
            f"{label} {s}~{e}: return={m.total_return*100:7.2f}%  sharpe={m.sharpe_ratio:6.2f}  "
            f"trades={m.total_trades:4d}  win={m.win_rate*100:5.1f}%  dd={m.max_drawdown*100:6.2f}%  "
            f"took {time.time()-t0:.1f}s",
            flush=True,
        )

    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"summary saved → {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
