"""
共享测试工具函数与 fixtures
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.stoploss import PositionInfo


# ---------------------------------------------------------------------------
# K 线数据生成
# ---------------------------------------------------------------------------

def make_kline_df(
    n: int = 150,
    seed: int = 42,
    trend: str = "random",
) -> pd.DataFrame:
    """生成模拟 K 线数据。

    Parameters
    ----------
    n : int
        数据行数
    seed : int
        随机种子
    trend : str
        趋势类型: "up" / "down" / "random" (默认)
    """
    rng = np.random.default_rng(seed)
    if trend == "up":
        close = 100 + np.cumsum(np.abs(rng.normal(0.1, 0.5, n)))
    elif trend == "down":
        close = 100 - np.cumsum(np.abs(rng.normal(0.1, 0.5, n)))
    else:
        close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + rng.uniform(0.5, 2, n)
    low = close - rng.uniform(0.5, 2, n)
    open_ = close + rng.uniform(-1, 1, n)
    volume = rng.integers(1000, 10000, n).astype(float)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


def make_inst_accumulation_df(n: int = 220) -> pd.DataFrame:
    """构造一个可触发 InstAccumulationStrategy 信号的数据集。"""
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    close: list[float] = []
    price = 100.0
    for i in range(n):
        if i < 140:
            price += 0.25
        elif i < 165:
            price += 0.35
        elif i < 175:
            price -= 0.70
        elif i == 175:
            price += 1.40
        else:
            price += 0.20
        close.append(round(price, 2))

    open_ = [round(c - 0.20, 2) for c in close]
    open_[175] = round(close[175] - 1.00, 2)  # 明确阳线反包
    high = [round(max(o, c) + 0.40, 2) for o, c in zip(open_, close)]
    low = [round(min(o, c) - 0.40, 2) for o, c in zip(open_, close)]
    volume = [float(10_000 + (i % 5) * 200) for i in range(n)]
    for i in range(90, 95):
        volume[i] = 32_000.0  # 周线倍量代理
    volume[175] = 30_000.0  # B1 当天量能放大

    return pd.DataFrame(
        {
            "date": dates,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        }
    )


# ---------------------------------------------------------------------------
# 止损模块测试工具
# ---------------------------------------------------------------------------

def make_position(
    code: str = "000001",
    buy_date: date = date(2024, 1, 10),
    buy_price: float = 10.0,
    shares: int = 1000,
    entry_low: float = 9.5,
    entry_open: float = 9.8,
) -> PositionInfo:
    """创建测试用持仓"""
    return PositionInfo(
        code=code,
        buy_date=buy_date,
        buy_price=buy_price,
        shares=shares,
        entry_context={"entry_low": entry_low, "entry_open": entry_open},
    )


def make_bar(
    date_val: date = date(2024, 1, 15),
    open_: float = 10.0,
    high: float = 10.5,
    low: float = 9.8,
    close: float = 10.2,
    volume: float = 10000,
) -> pd.Series:
    """创建测试用 K 线"""
    return pd.Series({
        "date": date_val,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


def make_history(n: int = 20, base_price: float = 10.0) -> pd.DataFrame:
    """创建测试用历史数据"""
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": [base_price] * n,
        "high": [base_price + 0.5] * n,
        "low": [base_price - 0.5] * n,
        "close": [base_price] * n,
        "volume": [10000.0] * n,
    })
