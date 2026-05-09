"""一次性 baseline 对比 — 11 个策略在新 engine 上同期回测。

数据加载一次复用，避免 11 次重复 IO。每个策略用 configs/strategies.json
里的 params 创建（跟 CLI 行为一致）。

输出：表格按 sharpe 降序，标识 0 trade 的策略，给 LOOP 候选建议。
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

logging.basicConfig(level=logging.WARNING, format="%(message)s")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy, list_strategies

START, END = "2024-01-01", "2024-12-31"
CAPITAL = 80000

paths = MarketDataPaths(ROOT / "data")
print(f"loading kline data from {paths.kline_day_dir}...", flush=True)
t0 = time.time()
data = load_kline_data(paths, adjust="qfq")
print(f"loaded {len(data)} stocks in {time.time()-t0:.1f}s", flush=True)

cfg_dict = load_strategies_config()
results = []
for name in list_strategies():
    params = cfg_dict.get(name, {}).get("params", {})
    try:
        strategy = get_strategy(name, **params)
    except Exception as e:
        print(f"  [{name}] failed to create: {e}", flush=True)
        continue
    print(f"running {name} ({START} ~ {END}, capital={CAPITAL}) ...", flush=True)
    t0 = time.time()
    engine = BacktestEngine(BacktestConfig(initial_capital=CAPITAL))
    result = engine.run(strategy, data, START, END)
    elapsed = time.time() - t0
    m = result.metrics
    results.append({
        "name": name,
        "sharpe": m.sharpe_ratio,
        "return": m.total_return,
        "annualized": m.annualized_return,
        "dd": m.max_drawdown,
        "trades": m.total_trades,
        "win_rate": m.win_rate,
        "pf": m.profit_factor,
        "elapsed": elapsed,
    })
    print(f"  done in {elapsed:.1f}s — sharpe={m.sharpe_ratio:.2f} return={m.total_return*100:.2f}% dd={m.max_drawdown*100:.1f}% trades={m.total_trades}", flush=True)

print()
print("=" * 100)
print(f"BASELINE COMPARISON — period {START} ~ {END}, initial_capital={CAPITAL}")
print("=" * 100)
print(f"{'strategy':<25} {'sharpe':>7} {'return':>9} {'annual':>8} {'dd':>7} {'trades':>7} {'win%':>6} {'pf':>5}")
print("-" * 100)
results.sort(key=lambda x: (x["trades"] == 0, -x["sharpe"]))  # 0 trades 排末尾，其余按 sharpe 降序
for r in results:
    flag = " (0 trade)" if r["trades"] == 0 else ""
    print(
        f"{r['name']:<25} "
        f"{r['sharpe']:>7.2f} "
        f"{r['return']*100:>8.2f}% "
        f"{r['annualized']*100:>7.2f}% "
        f"{r['dd']*100:>6.2f}% "
        f"{r['trades']:>7d} "
        f"{r['win_rate']*100:>5.1f}% "
        f"{r['pf']:>5.2f}"
        f"{flag}"
    )
print()
non_zero = [r for r in results if r["trades"] > 0]
if non_zero:
    top = non_zero[0]
    print(f"TOP CANDIDATE for next LOOP: {top['name']} (sharpe={top['sharpe']:.2f}, dd={top['dd']*100:.1f}%, trades={top['trades']})")
zero_trade = [r["name"] for r in results if r["trades"] == 0]
if zero_trade:
    print(f"Zero-trade (need config relax / data check): {', '.join(zero_trade)}")
