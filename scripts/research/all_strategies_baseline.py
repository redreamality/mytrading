"""一次性 baseline 对比 — 11 个策略在新 engine 上同期回测。

数据加载一次复用，避免 11 次重复 IO。每个策略用 configs/strategies.json
里的 params 创建（跟 CLI 行为一致）。

跑半年 IS (2024 H1) 作为快筛。每完成一个策略立即追加 summary，
中断后也能看到部分进度。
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
from mytrading.strategies import get_strategy, list_strategies

START, END = "2024-01-01", "2024-06-30"
CAPITAL = 80000
SUMMARY = ROOT / "artifacts" / "baseline_comparison.md"
SUMMARY.parent.mkdir(parents=True, exist_ok=True)
# 已知慢策略，单独跑或缩 universe；先排除让 baseline 跑通
SKIP = {"peak_kdj"}

paths = MarketDataPaths(ROOT / "data")
print(f"loading kline data from {paths.kline_day_dir}...", flush=True)
t0 = time.time()
data = load_kline_data(paths, adjust="qfq")
print(f"loaded {len(data)} stocks in {time.time()-t0:.1f}s", flush=True)

cfg_dict = load_strategies_config()

# 写表头（覆盖旧文件）
SUMMARY.write_text(
    f"# Strategy baseline comparison\n\n"
    f"Period: {START} ~ {END}, capital={CAPITAL}, universe={len(data)} stocks\n\n"
    f"| strategy | sharpe | return | dd | trades | win% | pf | elapsed |\n"
    f"|---|---:|---:|---:|---:|---:|---:|---:|\n",
    encoding="utf-8",
)

results = []
for name in list_strategies():
    if name in SKIP:
        print(f"SKIP {name} (in SKIP list)", flush=True)
        with SUMMARY.open("a", encoding="utf-8") as fh:
            fh.write(f"| {name} | SKIPPED | — | — | — | — | — | — |\n")
        continue
    params = cfg_dict.get(name, {}).get("params", {})
    print(f"running {name} (params={params}) ...", flush=True)
    t0 = time.time()
    try:
        strategy = get_strategy(name, **params)
        engine = BacktestEngine(BacktestConfig(initial_capital=CAPITAL))
        result = engine.run(strategy, data, START, END)
        m = result.metrics
        elapsed = time.time() - t0
        row = (
            f"| {name} | {m.sharpe_ratio:.2f} | {m.total_return*100:.2f}% | "
            f"{m.max_drawdown*100:.1f}% | {m.total_trades} | "
            f"{m.win_rate*100:.1f}% | {m.profit_factor:.2f} | {elapsed:.0f}s |\n"
        )
        results.append({"name": name, "sharpe": m.sharpe_ratio, "trades": m.total_trades})
        print(f"  done in {elapsed:.0f}s — sharpe={m.sharpe_ratio:.2f} return={m.total_return*100:.2f}% dd={m.max_drawdown*100:.1f}% trades={m.total_trades}", flush=True)
    except Exception as exc:
        elapsed = time.time() - t0
        traceback.print_exc()
        row = f"| {name} | CRASH | — | — | — | — | — | {elapsed:.0f}s |\n"
        results.append({"name": name, "sharpe": float("-inf"), "trades": 0, "crash": True})
        print(f"  CRASHED in {elapsed:.0f}s: {exc}", flush=True)

    with SUMMARY.open("a", encoding="utf-8") as fh:
        fh.write(row)

print()
print("=" * 80, flush=True)
print(f"All done. Summary written to {SUMMARY}", flush=True)
non_zero = [r for r in results if r.get("trades", 0) > 0 and not r.get("crash")]
non_zero.sort(key=lambda x: x["sharpe"], reverse=True)
if non_zero:
    print(f"\nTop 3 by sharpe:")
    for r in non_zero[:3]:
        print(f"  {r['name']:<25} sharpe={r['sharpe']:.2f} trades={r['trades']}", flush=True)
