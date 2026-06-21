"""构造一条能让 bbi_short_long 命中的合成 K 线，方便写单测。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mytrading.strategies.bbi_short_long import BBIShortLongStrategy
from mytrading.indicators import compute_bbi, compute_dif, compute_rsv


def fabricate(n: int = 80) -> pd.DataFrame:
    """合成 K 线：长期缓慢上升 + 最近 3 日 V 字 + 21 日内某天有过 low 突击下跌。

    关键：
      - 21 日 low_min 要远低于 3 日 low_min，才能让 close 同时满足 RSV_long>=70 与 RSV_short<25
      - BBI 用 MA(3,6,12,24) 平均，需要 ~30 天慢牛保证 uptrend
    """
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    close = np.linspace(100.0, 130.0, n)  # 缓慢上升 30%

    # 在 21 日窗口的前段（约 day n-15）安插一根 low 突击下跌 K，但 close 收回
    low = close - 0.5
    high = close + 0.5
    open_ = close - 0.1
    low[n - 15] = 60.0  # 这一天的 low 暴跌到 60，但 close 仍然在 ~120

    # 倒数 3 天：t-2 close 接近 3 日高位，t-1 close 跌破 3 日 low 但仍 >= 21 日 70 分位，t 反弹
    # day t-2: close 131, low 130, high 132
    close[n - 3] = 131.0
    low[n - 3] = 130.0
    high[n - 3] = 132.0
    open_[n - 3] = 130.5

    # day t-1: close 跌到 ~120（让 RSV_short(3) < 25，同时仍在 RSV_long(21) ≥ 70）
    # 3 日 low_min = min(low[t-3], 130, low[t-1])，需要 low[t-1] 很低 → 118
    # close[t-1] < 0.25 * (max_close_3 - 118) + 118 = 0.25 * (131 - 118) + 118 = 121.25
    close[n - 2] = 121.0
    low[n - 2] = 118.0
    high[n - 2] = 130.0
    open_[n - 2] = 129.0

    # day t: close 反弹 → 132 (创新 3 日 close 高点)
    close[n - 1] = 132.0
    low[n - 1] = 130.0
    high[n - 1] = 133.0
    open_[n - 1] = 121.5

    volume = np.full(n, 10000.0)

    return pd.DataFrame({
        "date": dates,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


def main() -> None:
    df = fabricate()
    rsv_short = compute_rsv(df, 3)
    rsv_long = compute_rsv(df, 21)
    bbi = compute_bbi(df)
    dif = compute_dif(df)
    print("Last 5 rows:")
    print(pd.DataFrame({
        "close": df["close"].tail(5).values,
        "low": df["low"].tail(5).values,
        "BBI": bbi.tail(5).values,
        "RSV_short": rsv_short.tail(5).values,
        "RSV_long": rsv_long.tail(5).values,
        "DIF": dif.tail(5).values,
    }))

    strat = BBIShortLongStrategy()  # 用新默认参数
    print(f"\n_passes_filters: {strat._passes_filters(df)}")


if __name__ == "__main__":
    main()
