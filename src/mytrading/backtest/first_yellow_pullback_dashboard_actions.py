from __future__ import annotations

from typing import Any

import pandas as pd


ACTION_ORDER = {
    "weak_anchor": 0,
    "yellow_touch": 1,
    "signal_reclaim": 2,
    "buy": 3,
    "stop_active": 4,
    "yellow_watch": 5,
    "white_armed": 6,
    "exit_decision": 7,
    "sell": 8,
}


def build_first_yellow_pullback_actions(
    case: dict[str, Any],
    frame: pd.DataFrame,
    white: pd.Series,
    yellow: pd.Series,
    analysis,
    signal_pos: int | None,
    params: dict[str, Any],
) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    if analysis.current_anchor is not None:
        _add(actions, "weak_anchor", frame, analysis.current_anchor, yellow, "弱势锚点", "白线不高于黄线，多头区间从下一交易日重新计数。")
    if analysis.current_touch is not None:
        _add(actions, "yellow_touch", frame, analysis.current_touch, frame["low"], "首次触黄线", "本轮多头区间第一次 low ≤ 黄线。")
    if signal_pos is not None:
        _add(actions, "signal_reclaim", frame, signal_pos, frame["close"], "收回黄线信号", "首次触碰事件收盘重新站上黄线。")
    buy_pos = dashboard_date_position(frame, case["buy_date"])
    if buy_pos is not None:
        _add(actions, "buy", frame, buy_pos, None, "次日开盘买入", f"成交价 {case['buy_price']:.2f}。", case["buy_price"])
        stop = case.get("initial_stop_price")
        if stop is not None:
            _add(actions, "stop_active", frame, buy_pos, None, "只输一根止损生效", f"实际买入 K 线低点下方 {params.get('stop_tick_buffer', 0.05):.2f}。", stop)
    for watch_pos in _yellow_watch_positions(case, frame, yellow):
        _add(
            actions,
            "yellow_watch",
            frame,
            watch_pos,
            frame["close"],
            "收盘跌破黄线观察",
            f"第 1 根收盘低于黄线，观察下一根能否站回 {float(yellow.iloc[watch_pos]):.2f}。",
        )
    armed_pos = _white_armed_position(case, frame, white, params)
    if armed_pos is not None:
        _add(actions, "white_armed", frame, armed_pos, white, "白线止盈武装", f"收益达到 {float(params.get('white_exit_min_profit', 0.03)):.1%} 且收盘站上白线。")
    for sell in case["sells"]:
        decision_pos = dashboard_date_position(frame, sell["decision_date"])
        decision_plot_pos = decision_pos or _nearest_position(frame, sell["decision_date"])
        if decision_plot_pos is not None:
            _add_on_date(
                actions,
                "exit_decision",
                frame,
                decision_plot_pos,
                sell["decision_date"],
                float(frame.iloc[decision_plot_pos]["close"]),
                _decision_label(sell),
                sell.get("exit_reason", ""),
            )
        sell_pos = dashboard_date_position(frame, sell["date"])
        sell_plot_pos = sell_pos or _nearest_position(frame, sell["date"])
        if sell_plot_pos is not None:
            _add_on_date(
                actions,
                "sell",
                frame,
                sell_plot_pos,
                sell["date"],
                sell["price"],
                "次日开盘卖出",
                f"成交价 {sell['price']:.2f}，本切片收益 {sell['return']:.2%}。",
            )
    return sorted(actions, key=lambda item: (item["date"], ACTION_ORDER[item["type"]]))


def dashboard_date_position(frame: pd.DataFrame, day: str) -> int | None:
    matches = frame.index[frame["date"].eq(str(day)[:10])]
    return None if len(matches) == 0 else int(matches[0])


def _nearest_position(frame: pd.DataFrame, day: str) -> int | None:
    prior = frame.index[frame["date"].le(str(day)[:10])]
    if len(prior):
        return int(prior[-1])
    return None if frame.empty else 0


def _white_armed_position(case, frame, white, params):
    buy_pos = dashboard_date_position(frame, case["buy_date"])
    end_pos = _holding_end_position(case, frame)
    if buy_pos is None or end_pos < buy_pos:
        return None
    closes = frame["close"].astype(float)
    returns = closes / float(case["buy_price"]) - 1.0
    threshold = float(params.get("white_exit_min_profit", 0.03))
    matches = frame.index[
        (frame.index >= buy_pos)
        & (frame.index <= end_pos)
        & (returns >= threshold)
        & (closes >= white)
    ]
    return None if len(matches) == 0 else int(matches[0])


def _yellow_watch_positions(case, frame, yellow) -> list[int]:
    buy_pos = dashboard_date_position(frame, case["buy_date"])
    end_pos = _holding_end_position(case, frame)
    if buy_pos is None or end_pos < buy_pos:
        return []
    below = frame["close"].astype(float) < yellow.astype(float)
    held_below = below.loc[buy_pos:end_pos]
    starts = held_below & ~held_below.shift(1, fill_value=False)
    return [int(position) for position in held_below.index[starts]]


def _holding_end_position(case, frame) -> int:
    positions = [
        position
        for sell in case["sells"]
        if (position := _nearest_position(frame, sell["decision_date"])) is not None
    ]
    return max(positions, default=-1)


def _add(actions, action_type, frame, pos, series, label, detail, price=None):
    value = price if price is not None else series.iloc[pos]
    day = str(frame.iloc[pos]["date"])
    _append_action(actions, action_type, day, day, value, label, detail)


def _add_on_date(actions, action_type, frame, plot_pos, day, price, label, detail):
    _append_action(
        actions,
        action_type,
        str(day)[:10],
        str(frame.iloc[plot_pos]["date"]),
        price,
        label,
        detail,
    )


def _append_action(actions, action_type, day, plot_day, value, label, detail):
    actions.append(
        {
            "type": action_type,
            "date": day,
            "plot_date": plot_day,
            "price": round(float(value), 4),
            "label": label,
            "detail": detail,
        }
    )


def _decision_label(sell: dict[str, Any]) -> str:
    if "黄线止损" in str(sell.get("exit_reason", "")):
        return "黄线二次收盘止损判断"
    if sell.get("reason_key") == "strategy_stop_loss":
        return "只输一根止损判断"
    if "白线" in str(sell.get("exit_reason", "")):
        return "白线止盈判断"
    if sell.get("reason_key") == "halt_liquidation":
        return "停牌清算判断"
    return "退出判断"
