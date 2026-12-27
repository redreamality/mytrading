from __future__ import annotations

from math import isfinite

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.engine_trading import get_price_with_slippage
from mytrading.backtest.price_limit import blocked_at_open
from mytrading.close_decision.model_portfolio import ModelPortfolioState, ModelPosition


def _quote(data, code, day):
    frame = data.get(code)
    if frame is None or frame.empty or str(frame.iloc[-1]["date"])[:10] != day:
        raise ValueError(f"{code} {day} 行情待核，暂停结算")
    bar = frame.iloc[-1]
    if bar.get("volume") == 0:
        return None
    if len(frame) < 2:
        raise ValueError(f"{code} 缺少前收盘价")
    values = [float(v) for v in (frame.iloc[-2]["close"], bar["open"], bar["close"], bar["low"])]
    if not all(isfinite(v) and v > 0 for v in values):
        raise ValueError(f"{code} 价格待核，暂停结算")
    return values


def settle(previous, data, day, config):
    state = ModelPortfolioState.from_dict(previous["settled"])
    plan = previous["plan"]
    targets = {p["code"]: p for p in plan["resulting_state"]["positions"]}
    held = {p.code: p for p in state.positions}
    costs = CostCalculator(config.trading_costs)
    fills = []
    orders = [a for a in plan["actions"] if a["action"] in ("buy", "trim", "sell")]
    quotes = {c: _quote(data, c, day) for c in set(held) | {a["code"] for a in orders}}
    for action in sorted(orders, key=lambda a: a["action"] == "buy"):
        code = action["code"]
        buy = action["action"] == "buy"
        qty = action["shares"]
        row = dict(code=code, action=action["action"], requested=qty, filled=0, fee=0,
                   reference=action["reference_price"], price=None, cash_delta=0)
        fills.append(row)
        quote = quotes[code]
        if quote is None:
            row["reason"] = "suspended"
            continue
        prev, opening, close, low = quote
        row["open"] = opening
        if config.enable_price_limits and blocked_at_open(code, prev, opening, buy):
            row["reason"] = "limit_up" if buy else "limit_down"
            continue
        price = get_price_with_slippage(opening, buy, config.slippage)
        if buy:
            if code in held or len(held) >= config.max_positions:
                row["reason"] = "capacity"
                continue
            qty = min(qty, int(state.cash / price / 100) * 100)
            while qty and qty * price + costs.calculate_buy_cost(qty * price) > state.cash:
                qty -= 100
            if not qty:
                row["reason"] = "insufficient_cash"
                continue
            fee = costs.calculate_buy_cost(qty * price)
            delta = -qty * price - fee
            pos = ModelPosition.from_dict(targets[code])
            pos.entry_date, pos.entry_price, pos.shares = day, price, qty
            pos.entry_context.update(signal_date=plan["decision_date"], entry_buy_bar_open=opening,
                                     entry_buy_bar_low=low)
            held[code] = pos
        else:
            fee = costs.calculate_sell_cost(qty * price)
            delta = qty * price - fee
            if qty == held[code].shares:
                del held[code]
            else:
                # 减仓标志只能在成交后生效。
                held[code] = ModelPosition.from_dict(targets[code])
        state.cash += delta
        row.update(price=price, fee=fee, filled=qty, cash_delta=delta,
                   reason="filled" if qty == action["shares"] else "cash_reduced")

    for action in plan["actions"]:
        if action["action"] == "hold":
            code = action["code"]
            held[code] = ModelPosition.from_dict(targets[code])
    for code, pos in held.items():
        if quotes[code]:
            pos.current_price = quotes[code][2]
    state.positions = list(held.values())
    state.previous_state_date, state.as_of_date = state.as_of_date, day
    return state, fills
