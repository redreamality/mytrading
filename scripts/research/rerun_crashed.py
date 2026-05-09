"""重跑修复后的 breakout_volume / big_bullish。

写日志和 summary 到独立文件，避免 stdout buffer 不可见。
"""
from __future__ import annotations

import logging
import sys
import time
import traceback
from pathlib import Path

logging.basicConfig(level=logging.WARNING, format="%(message)s")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy

LOG = ROOT / "artifacts" / "rerun_crashed.log"
LOG.parent.mkdir(parents=True, exist_ok=True)
LOG.write_text("", encoding="utf-8")  # truncate

def log(msg):
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}\n"
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line)

START, END = "2024-01-01", "2024-06-30"
CAPITAL = 80000
TARGETS = ["breakout_volume", "big_bullish"]

paths = MarketDataPaths(ROOT / "data")
log(f"loading kline data from {paths.kline_day_dir}...")
t0 = time.time()
data = load_kline_data(paths, adjust="qfq")
log(f"loaded {len(data)} stocks in {time.time()-t0:.1f}s")

cfg = load_strategies_config()
results = []
for name in TARGETS:
    params = cfg.get(name, {}).get("params", {})
    log(f"running {name} (params={params}) ...")
    t0 = time.time()
    try:
        s = get_strategy(name, **params)
        e = BacktestEngine(BacktestConfig(initial_capital=CAPITAL))
        r = e.run(s, data, START, END)
        m = r.metrics
        elapsed = time.time() - t0
        result = (
            f"| {name} | {m.sharpe_ratio:.2f} | {m.total_return*100:.2f}% | "
            f"{m.max_drawdown*100:.1f}% | {m.total_trades} | "
            f"{m.win_rate*100:.1f}% | {m.profit_factor:.2f} | {elapsed:.0f}s |"
        )
        log(f"DONE {name} in {elapsed:.0f}s: {result}")
        results.append(result)
    except Exception:
        elapsed = time.time() - t0
        tb = traceback.format_exc()
        log(f"CRASH {name} in {elapsed:.0f}s\n{tb}")
        results.append(f"| {name} | CRASH | — | — | — | — | — | {elapsed:.0f}s |")

log("=" * 60)
log("SUMMARY:")
for r in results:
    log(r)
