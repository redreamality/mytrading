"""次日开盘成交 + 停牌强平。

回测主循环按 T 日做决策，把 buy/sell 推到 pending，T+1 日开盘价（next open）
执行。消除"信号触发当日 close 价成交"的 lookahead bias。

停牌检测：持仓票最后一根 K 线距今超过 `MAX_HALT_DAYS` 视为长期停牌，
按最后已知 close 强平退出。
"""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

from mytrading.backtest.engine_trading import execute_buy, execute_sell
from mytrading.backtest.exit_rules import ExitDecision
from mytrading.backtest.price_limit import blocked_at_open
from mytrading.backtest.research_mode import has_position_capacity
from mytrading.backtest.signal_cache import filter_by_date

if TYPE_CHECKING:
    from mytrading.backtest.engine import BacktestEngine
    from mytrading.backtest.models import Position
    from mytrading.strategies import StrategyBase


MAX_HALT_DAYS = 30


def liquidate_halts(
    positions: list["Position"], data: dict[str, pd.DataFrame],
    current_date: date, **sell_ctx,
) -> float:
    """对超过 MAX_HALT_DAYS 没有 K 线数据的持仓强平。返回更新后的 capital。"""
    capital = sell_ctx.get("capital")
    for pos in list(positions):
        if pos.code not in data:
            continue
        hist = filter_by_date(data[pos.code], current_date, "le")
        if hist.empty:
            continue
        last_date = pd.Timestamp(hist.iloc[-1]["date"]).date()
        if (current_date - last_date).days <= MAX_HALT_DAYS:
            continue
        price = float(hist.iloc[-1]["close"])
        ctx = dict(sell_ctx)
        ctx["capital"] = capital
        _, is_full, capital = execute_sell(
            pos, price, current_date, "停牌强平", 1.0,
            reason_key="halt_liquidation", decision_layer="risk", **ctx,
        )
        if is_full and pos in positions:
            positions.remove(pos)
    return capital


def execute_pending_sells(
    pending: list[tuple["Position", ExitDecision] | tuple["Position", ExitDecision, date]],
    positions: list["Position"], data: dict[str, pd.DataFrame],
    current_date: date, *, use_close: bool = False, **sell_ctx,
) -> float:
    """对 pending sells 用今日开盘价（默认）或当日收盘价（use_close=True，ablation）成交。"""
    capital = sell_ctx.get("capital")
    price_col = "close" if use_close else "open"
    for item in pending:
        pos, decision = item[0], item[1]
        decision_date = item[2] if len(item) > 2 else None
        if pos not in positions:
            continue
        if pos.code not in data:
            continue
        row = filter_by_date(data[pos.code], current_date, "eq")
        if row.empty:
            continue
        if not use_close and _blocked(pos.code, data[pos.code], current_date, sell_ctx["config"], False):
            continue
        price = float(row.iloc[0][price_col])
        ctx = dict(sell_ctx)
        ctx["capital"] = capital
        _, is_full, capital = execute_sell(
            pos, price, current_date, decision.reason, decision.sell_ratio,
            reason_key=decision.reason_key, decision_layer=decision.decision_layer,
            reason_context=decision.reason_context, decision_date=decision_date, **ctx,
        )
        if is_full and pos in positions:
            positions.remove(pos)
    return capital


def _blocked(code, frame, day, config, buy):
    hist = filter_by_date(frame, day, "le")
    bar = hist.iloc[-1]
    if bar.get("volume") == 0 or not (0 < float(bar["open"]) < float("inf")):
        return True
    if not config.enable_price_limits or len(hist) < 2:
        return False
    previous = float(hist.iloc[-2]["close"])
    return not (0 < previous < float("inf")) or blocked_at_open(code, previous, float(bar["open"]), buy)


def execute_pending_buys(
    pending: list[tuple[str, date]], data: dict[str, pd.DataFrame],
    current_date: date, strategy: "StrategyBase", max_positions: int,
    *, use_close: bool = False, **trading_ctx,
) -> float:
    """对 pending buys 用今日开盘价（默认）或当日收盘价（use_close=True，ablation）成交。"""
    capital = trading_ctx.get("capital")
    positions = trading_ctx.get("positions")
    price_col = "close" if use_close else "open"
    for code, decision_date in pending:
        if not has_position_capacity(len(positions), 0, trading_ctx["config"]):
            break
        if any(p.code == code for p in positions):
            continue
        if code not in data:
            continue
        row = filter_by_date(data[code], current_date, "eq")
        if row.empty:
            continue
        if not use_close and _blocked(code, data[code], current_date, trading_ctx["config"], True):
            continue
        price = float(row.iloc[0][price_col])
        hist = filter_by_date(data[code], decision_date, "le")
        if hist.empty:
            continue
        ctx = dict(trading_ctx)
        ctx["capital"] = capital
        _, capital = execute_buy(
            code, price, current_date, strategy, hist,
            signal_date=decision_date, current_bar=row.iloc[0], **ctx,
        )
    return capital


def execute_same_day_close(
    engine: "BacktestEngine", current_date: date,
    data: dict[str, pd.DataFrame], strategy: "StrategyBase",
    date_to_codes,
) -> float:
    """Ablation: 旧 engine 行为 — T 日决策 + T 日 close 成交（lookahead bias 回归）。"""
    local_sells: list = []
    local_buys: list = []
    engine._collect_pending_sells(local_sells, data, current_date, strategy)
    engine._collect_pending_buys(local_buys, data, current_date, strategy, date_to_codes)
    # 关键：sells 后立刻同步回 engine.capital，否则 _trading_ctx() 读到的
    # 是 sell 前的旧值，sells 收益丢失（导致 fixed_pos × all-OFF 严重失真）
    engine.capital = execute_pending_sells(
        local_sells, engine.positions, data, current_date,
        use_close=True, **engine._sell_ctx(),
    )
    engine.capital = execute_pending_buys(
        local_buys, data, current_date, strategy,
        engine.config.max_positions, use_close=True, **engine._trading_ctx(),
    )
    return engine.capital
