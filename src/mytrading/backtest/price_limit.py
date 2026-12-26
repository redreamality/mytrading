"""A 股涨跌停判定。

按板块识别涨跌停阈值（主板 ±10%、创业板/科创板 ±20%、北交所 ±30%），
并提供基于"当日 close vs 前一日 close"的涨跌停判定。

回测引擎在买入时跳过涨停板个股、卖出时跳过跌停板个股，避免假成交。
"""
from __future__ import annotations

import pandas as pd

LIMIT_TOLERANCE = 0.005  # 0.5% 容忍带，覆盖小数误差与停盘时段微调


def limit_threshold(code: str) -> float:
    """返回该代码的涨跌停幅度（小数，如 0.10 = 10%）。"""
    code = str(code).zfill(6)
    if code.startswith(("30", "688")):
        return 0.20
    if code.startswith(("83", "87", "92")):
        return 0.30
    return 0.10


def _pct_change(hist: pd.DataFrame) -> float | None:
    if len(hist) < 2:
        return None
    cur = float(hist.iloc[-1]["close"])
    prev = float(hist.iloc[-2]["close"])
    if prev <= 0:
        return None
    return cur / prev - 1.0


def _open_pct_change(hist: pd.DataFrame) -> float | None:
    """返回最后一根 K 线开盘相对前一收盘的涨跌幅。"""
    if len(hist) < 2 or "open" not in hist.columns:
        return None
    current_open = float(hist.iloc[-1]["open"])
    previous_close = float(hist.iloc[-2]["close"])
    if previous_close <= 0:
        return None
    return current_open / previous_close - 1.0


def is_limit_up(code: str, hist: pd.DataFrame) -> bool:
    pct = _pct_change(hist)
    if pct is None:
        return False
    threshold = limit_threshold(code) - LIMIT_TOLERANCE
    return pct >= threshold


def is_limit_down(code: str, hist: pd.DataFrame) -> bool:
    pct = _pct_change(hist)
    if pct is None:
        return False
    threshold = -(limit_threshold(code) - LIMIT_TOLERANCE)
    return pct <= threshold


def blocked_at_open(code: str, previous: float, opening: float, buy: bool) -> bool:
    change = opening / previous - 1
    return (change if buy else -change) >= limit_threshold(code) - LIMIT_TOLERANCE


def is_limit_down_at_open(code: str, hist: pd.DataFrame) -> bool:
    pct = _open_pct_change(hist)
    if pct is None:
        return False
    threshold = -(limit_threshold(code) - LIMIT_TOLERANCE)
    return pct <= threshold
