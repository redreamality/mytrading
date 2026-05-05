"""
RSI 指标
"""
from __future__ import annotations

import pandas as pd


def compute_rsi(df: pd.DataFrame, n: int = 14) -> pd.Series:
    close = df["close"].astype(float)
    delta = close.diff()
    gains = delta.clip(lower=0.0)
    losses = (-delta).clip(lower=0.0)
    avg_gain = gains.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    avg_loss = losses.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    safe_loss = avg_loss.mask(avg_loss == 0.0)
    rs = avg_gain / safe_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi.astype(float).fillna(100.0)
