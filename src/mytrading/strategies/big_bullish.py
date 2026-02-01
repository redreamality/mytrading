"""
BigBullishStrategy - 暴力K战法
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register
from mytrading.indicators import compute_zx_lines


@register("big_bullish")
class BigBullishStrategy(StrategyBase):
    """
    暴力K战法选股策略

    过滤条件：
    1) 长阳：当日涨幅 > up_pct_threshold
    2) 上影线比例 < upper_wick_pct_max
    3) 放量：当日成交量 > 前 n 日均量 * vol_multiple
    4) 收盘价 < ZXDQ * close_lt_zxdq_mult（偏离短线小于阈值）
    """

    name = "big_bullish"
    description = "暴力K战法：长阳 + 放量 + 知行线"

    def __init__(
        self,
        *,
        up_pct_threshold: float = 0.04,
        upper_wick_pct_max: float = 0.5,
        vol_lookback_n: int = 20,
        vol_multiple: float = 1.5,
        min_history: int | None = None,
        require_bullish_close: bool = True,
        ignore_zero_volume: bool = True,
        close_lt_zxdq_mult: float = 1.0,
    ) -> None:
        self.up_pct_threshold = float(up_pct_threshold)
        self.upper_wick_pct_max = float(upper_wick_pct_max)
        self.vol_lookback_n = int(vol_lookback_n)
        self.vol_multiple = float(vol_multiple)
        self.require_bullish_close = bool(require_bullish_close)
        self.ignore_zero_volume = bool(ignore_zero_volume)
        self.close_lt_zxdq_mult = float(close_lt_zxdq_mult)
        self.eps = float(1e-12)
        self.min_history = int(min_history) if min_history is not None else (self.vol_lookback_n + 2)
        super().__init__(
            up_pct_threshold=up_pct_threshold,
            upper_wick_pct_max=upper_wick_pct_max,
            vol_lookback_n=vol_lookback_n,
            vol_multiple=vol_multiple,
            min_history=min_history,
            require_bullish_close=require_bullish_close,
            ignore_zero_volume=ignore_zero_volume,
            close_lt_zxdq_mult=close_lt_zxdq_mult,
        )

    def _validate_params(self) -> None:
        if self.up_pct_threshold <= 0:
            raise ValueError("up_pct_threshold 应 > 0")
        if self.upper_wick_pct_max < 0:
            raise ValueError("upper_wick_pct_max 应 >= 0")
        if self.vol_lookback_n < 1:
            raise ValueError("vol_lookback_n 应 >= 1")
        if self.vol_multiple <= 0:
            raise ValueError("vol_multiple 应 > 0")
        if self.close_lt_zxdq_mult <= 0:
            raise ValueError("close_lt_zxdq_mult 应 > 0")

    @staticmethod
    def _to_float(x) -> float:
        try:
            return float(x)
        except Exception:
            return float("nan")

    def _upper_wick_pct(self, o: float, h: float, c: float) -> float:
        return (h - max(o, c)) / max(o, c)

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        if hist is None or hist.empty:
            return False

        hist = hist.sort_values("date").copy()

        if len(hist) < self.min_history:
            return False
        if len(hist) < (self.vol_lookback_n + 2):
            return False

        today = hist.iloc[-1]
        prev = hist.iloc[-2]

        oT = self._to_float(today.get("open"))
        hT = self._to_float(today.get("high"))
        lT = self._to_float(today.get("low"))
        cT = self._to_float(today.get("close"))
        vT = self._to_float(today.get("volume"))

        cP = self._to_float(prev.get("close"))

        if not (
            np.isfinite(oT)
            and np.isfinite(hT)
            and np.isfinite(lT)
            and np.isfinite(cT)
            and np.isfinite(vT)
            and np.isfinite(cP)
        ):
            return False
        if cP <= 0 or cT <= 0:
            return False
        if hT < max(oT, cT) or lT > min(oT, cT):
            return False

        if self.require_bullish_close and not (cT >= oT):
            return False

        # 1) 长阳：涨幅 > 阈值
        pct_chg = cT / cP - 1.0
        if pct_chg <= self.up_pct_threshold:
            return False

        # 2) 上影线百分比 < 阈值
        wick_pct = self._upper_wick_pct(oT, hT, cT)
        if not np.isfinite(wick_pct):
            return False
        if wick_pct >= self.upper_wick_pct_max:
            return False

        # 3) 放量：当日成交量 > 前 n 日均量 * 倍数
        vol_hist = hist["volume"].iloc[-(self.vol_lookback_n + 1) : -1].astype(float)
        if self.ignore_zero_volume:
            vol_hist = vol_hist.replace(0, np.nan).dropna()

        if len(vol_hist) < max(3, int(self.vol_lookback_n * 0.6)):
            return False

        avg_vol = float(vol_hist.mean())
        if not (np.isfinite(avg_vol) and avg_vol > 0):
            return False

        if vT < self.vol_multiple * avg_vol:
            return False

        # 4) 偏离短线小于阈值
        try:
            zxdq, _ = compute_zx_lines(hist)
            zxdq_T = float(zxdq.iloc[-1])
        except Exception:
            zxdq_T = float("nan")

        if not np.isfinite(zxdq_T):
            return False
        else:
            if not (cT < zxdq_T * self.close_lt_zxdq_mult):
                return False

        return True

    def select(self, date: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        picks: list[str] = []
        need_len = max(self.min_history, self.vol_lookback_n + 2)
        date_cmp = date.date() if hasattr(date, "date") else date

        for code, df in data.items():
            if df is None or df.empty:
                continue
            hist = df[df["date"] <= date_cmp].tail(need_len)
            if len(hist) < need_len:
                continue
            if self._passes_filters(hist):
                picks.append(code)

        return picks
