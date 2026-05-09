"""Ablation study: 哪个新 engine 特性吃掉了 alpha？

在 inst_accumulation（baseline 唯一非负 sharpe 策略）上跑 6 个配置：
1. baseline — 当前所有特性 ON
2. slippage=0
3. enable_price_limits=False（涨停照常买、跌停照常卖）
4. use_fixed_position_size=False（capital × pct 几何递减）
5. next_open_execution=False（T 日 close 成交，lookahead 回归）
6. all-OFF — 上述四项全 OFF（≈ 旧 engine 行为，但保留 cumprod fix）

写日志到 artifacts/ablation_engine.log，summary 到 artifacts/ablation_summary.md。
"""
from __future__ import annotations

import dataclasses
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

LOG = ROOT / "artifacts" / "ablation_engine.log"
SUMMARY = ROOT / "artifacts" / "ablation_summary.md"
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
    ("baseline (all ON)", {}),
    ("slippage=0", {"slippage": 0.0}),
    ("price_limits OFF", {"enable_price_limits": False}),
    ("fixed_pos OFF", {"use_fixed_position_size": False}),
    ("next_open OFF", {"next_open_execution": False}),
    ("all-OFF (legacy-ish)", {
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
log(f"strategy={STRATEGY} params={strat_params}")

results = []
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
        results.append({
            "label": label, "sharpe": m.sharpe_ratio,
            "return": m.total_return, "dd": m.max_drawdown,
            "trades": m.total_trades, "win_rate": m.win_rate,
            "pf": m.profit_factor, "elapsed": elapsed,
        })
    except Exception:
        elapsed = time.time() - t0
        log(f"CRASH in {elapsed:.0f}s\n{traceback.format_exc()}")
        results.append({"label": label, "crash": True, "elapsed": elapsed})

# Write summary table
lines = [
    f"# Ablation: which engine feature kills alpha?\n",
    f"Strategy: **{STRATEGY}**, Period: {START} ~ {END}, Capital: {CAPITAL}\n",
    "| config | sharpe | Δsharpe | return | dd | trades | win% | pf | elapsed |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
]
baseline_sharpe = next((r["sharpe"] for r in results if r["label"].startswith("baseline") and "sharpe" in r), None)
for r in results:
    if r.get("crash"):
        lines.append(f"| {r['label']} | CRASH | — | — | — | — | — | — | {r['elapsed']:.0f}s |")
        continue
    delta = (r["sharpe"] - baseline_sharpe) if baseline_sharpe is not None else 0
    lines.append(
        f"| {r['label']} | {r['sharpe']:.3f} | {delta:+.3f} | "
        f"{r['return']*100:.2f}% | {r['dd']*100:.1f}% | {r['trades']} | "
        f"{r['win_rate']*100:.1f}% | {r['pf']:.2f} | {r['elapsed']:.0f}s |"
    )

SUMMARY.write_text("\n".join(lines) + "\n", encoding="utf-8")
log(f"\nSummary written to {SUMMARY}")
log("=" * 60)
for line in lines:
    log(line)
