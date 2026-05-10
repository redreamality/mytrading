"""重跑 ablation 中的 next_open OFF / all-OFF 两个配置（修了 capital 同步 bug 后）。

对应 ablation_engine_features.py 的第 5 和第 6 个配置。前 4 个走 next_open=True 路径，
未受影响，无需重跑。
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

LOG = ROOT / "artifacts" / "ablation_rerun.log"
LOG.parent.mkdir(parents=True, exist_ok=True)
LOG.write_text("", encoding="utf-8")

def log(msg):
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}\n"
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line)

START, END = "2024-01-01", "2024-06-30"
CAPITAL = 80000
STRATEGY = "inst_accumulation"

CONFIGS = [
    ("next_open OFF (post-fix)", {"next_open_execution": False}),
    ("all-OFF (post-fix)", {
        "slippage": 0.0,
        "enable_price_limits": False,
        "use_fixed_position_size": False,
        "next_open_execution": False,
    }),
]

paths = MarketDataPaths(ROOT / "data")
log(f"loading kline data...")
t0 = time.time()
data = load_kline_data(paths, adjust="qfq")
log(f"loaded {len(data)} stocks in {time.time()-t0:.1f}s")

cfg_dict = load_strategies_config()
strat_params = cfg_dict.get(STRATEGY, {}).get("params", {})

for label, overrides in CONFIGS:
    log(f"\n=== {label} ===")
    log(f"overrides: {overrides}")
    t0 = time.time()
    try:
        cfg = BacktestConfig(initial_capital=CAPITAL, **overrides)
        s = get_strategy(STRATEGY, **strat_params)
        e = BacktestEngine(cfg)
        r = e.run(s, data, START, END)
        m = r.metrics
        elapsed = time.time() - t0
        log(f"DONE in {elapsed:.0f}s — sharpe={m.sharpe_ratio:.3f} return={m.total_return*100:.2f}% dd={m.max_drawdown*100:.1f}% trades={m.total_trades} win%={m.win_rate*100:.1f} pf={m.profit_factor:.2f}")
    except Exception:
        log(f"CRASH\n{traceback.format_exc()}")
log("done")
