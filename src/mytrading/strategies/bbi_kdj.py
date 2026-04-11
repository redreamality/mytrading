# ABOUTME: BBI-KDJ（少妇战法）选股策略实现。条件：BBI 导数上升 + KDJ 超卖 + DIF>0。
# 含基于前缀和的 precompute_signals 预计算优化，将逐日选股提速至摊还 O(1)。
"""
BBIKDJStrategy - 少妇战法

自适应 BBI(导数) + KDJ 选股策略
"""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register
from mytrading.indicators import (
    compute_bbi,
    compute_kdj,
    compute_dif,
    bbi_deriv_uptrend,
    validate_kdj_oversold,
)

if TYPE_CHECKING:
    from mytrading.stoploss import PositionInfo


@register("bbi_kdj")
class BBIKDJStrategy(StrategyBase):
    """
    自适应 *BBI(导数)* + *KDJ* 选股策略（少妇战法）

    过滤条件：
    - BBI: 允许 bbi_q_threshold 比例的回撤
    - KDJ: J < threshold；或位于历史 J 的 j_q_threshold 分位及以下
    - MACD: DIF > 0
    - 收盘价波动幅度 <= price_range_pct
    """

    name = "bbi_kdj"
    description = "少妇战法：BBI导数上升 + KDJ超卖 + DIF>0"

    def __init__(
        self,
        j_threshold: float = -5,
        bbi_min_window: int = 20,
        max_window: int = 60,
        price_range_pct: float = 0.5,
        bbi_q_threshold: float = 0.1,
        j_q_threshold: float = 0.10,
    ) -> None:
        """
        初始化 BBI-KDJ 策略。

        Parameters
        ----------
        j_threshold : float
            KDJ J 值绝对阈值，J < 该值视为超卖
        bbi_min_window : int
            BBI 上升趋势检测的最小窗口（天数）
        max_window : int
            历史数据回看窗口（天数），用于 BBI/KDJ/价格波动计算
        price_range_pct : float
            max_window 窗口内收盘价最大波动幅度（high/low - 1），超过则过滤
        bbi_q_threshold : float
            BBI 一阶差分的分位数阈值，允许该比例的回撤仍视为上升
        j_q_threshold : float
            J 值历史分位数阈值，J <= quantile(J, q) 也视为超卖
        """
        self.j_threshold = j_threshold
        self.bbi_min_window = bbi_min_window
        self.max_window = max_window
        self.price_range_pct = price_range_pct
        self.bbi_q_threshold = bbi_q_threshold
        self.j_q_threshold = j_q_threshold
        super().__init__(
            j_threshold=j_threshold,
            bbi_min_window=bbi_min_window,
            max_window=max_window,
            price_range_pct=price_range_pct,
            bbi_q_threshold=bbi_q_threshold,
            j_q_threshold=j_q_threshold,
        )

    def _validate_params(self) -> None:
        if self.bbi_min_window < 1:
            raise ValueError("bbi_min_window must be >= 1")
        if self.max_window < self.bbi_min_window:
            raise ValueError("max_window must be >= bbi_min_window")

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        return hist.tail(self.max_window + 20)

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        hist = hist.copy()
        hist["BBI"] = compute_bbi(hist)

        # 0. 收盘价波动幅度约束（最近 max_window 根 K 线）
        win = hist.tail(self.max_window)
        high, low = win["close"].max(), win["close"].min()
        if low <= 0 or (high / low - 1) > self.price_range_pct:
            return False

        # 1. BBI 上升（允许部分回撤）
        if not bbi_deriv_uptrend(
            hist["BBI"],
            min_window=self.bbi_min_window,
            max_window=self.max_window,
            q_threshold=self.bbi_q_threshold,
        ):
            return False

        # 2. KDJ 过滤 - 使用统一验证函数
        kdj = compute_kdj(hist)
        if not validate_kdj_oversold(
            kdj,
            j_threshold=self.j_threshold,
            j_q_threshold=self.j_q_threshold,
            max_window=self.max_window,
        ):
            return False

        # 3. MACD：DIF > 0
        hist["DIF"] = compute_dif(hist)
        return bool(hist["DIF"].iloc[-1] > 0)

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        """
        一次性预计算所有股票的信号，避免逐日重复计算指标。

        对每只股票：一次性计算 BBI、KDJ(J)、DIF 列，并利用前缀和
        将 BBI uptrend 检查从 O(w) 降到摊还 O(1)，大幅提升性能。

        BBI uptrend 条件 ``np.quantile(diffs, q) >= 0`` 使用线性插值。
        通过前缀和统计负数个数 neg_count，对比排序后的分位位置
        ``j = floor(q * (n-1))``：
        - neg_count <= j → 一定 True（O(1)）
        - neg_count > j + 1 → 一定 False（O(1)）
        - neg_count == j + 1 → 边界情况，回退到 np.quantile（极少发生）
        """
        if not trading_days:
            return {}

        signals: dict[str, list[date]] = {}
        min_w = self.bbi_min_window
        max_w = self.max_window
        q_thr = self.bbi_q_threshold
        tail_len = max_w + 20

        for code, df in data.items():
            # 将日期转为 date 类型以统一比较
            if df["date"].dtype == "object":
                dates = df["date"].values
            else:
                dates = pd.to_datetime(df["date"]).dt.date.values

            # 一次性计算全部指标
            bbi = compute_bbi(df).values
            kdj = compute_kdj(df)
            j_vals = kdj["J"].values
            dif_vals = compute_dif(df).values
            close_vals = df["close"].values

            # BBI 差分前缀和：用于 O(1) 统计窗口内负 diff 个数
            bbi_diff = np.diff(bbi)  # bbi_diff[i] = bbi[i+1] - bbi[i]
            nan_mask = np.isnan(bbi_diff)
            is_neg = (bbi_diff < 0).astype(np.float64)
            is_neg[nan_mask] = 0.0
            is_valid = (~nan_mask).astype(np.float64)
            cumsum_neg = np.empty(len(is_neg) + 1)
            cumsum_neg[0] = 0.0
            np.cumsum(is_neg, out=cumsum_neg[1:])
            cumsum_valid = np.empty(len(is_valid) + 1)
            cumsum_valid[0] = 0.0
            np.cumsum(is_valid, out=cumsum_valid[1:])

            # 找到第一个非 NaN BBI 的位置
            bbi_notnan = ~np.isnan(bbi)
            if not bbi_notnan.any():
                continue
            first_valid_bbi = int(np.argmax(bbi_notnan))

            code_signals: list[date] = []

            for day in trading_days:
                # 找到 day 在 dates 中的位置（<= day 的最后一个）
                idx = np.searchsorted(dates, day, side="right") - 1
                if idx < 0 or dates[idx] != day:
                    continue

                end = idx + 1  # exclusive

                # 条件 0: 价格波动幅度
                win_start = max(0, end - max_w)
                win_close = close_vals[win_start:end]
                c_high = win_close.max()
                c_low = win_close.min()
                if c_low <= 0 or (c_high / c_low - 1) > self.price_range_pct:
                    continue

                # 条件 1: BBI 上升趋势（前缀和加速版）
                window_start = max(0, end - tail_len)
                seg_first_valid = max(window_start, first_valid_bbi)
                n_valid = end - seg_first_valid
                if n_valid < min_w:
                    continue

                longest = min(n_valid, max_w)
                uptrend = False
                for w in range(longest, min_w - 1, -1):
                    seg_start = end - w
                    if seg_start < seg_first_valid:
                        continue
                    if bbi[seg_start] <= 0:
                        continue
                    # diff 窗口: bbi_diff[seg_start:end-1]
                    diff_len = int(
                        cumsum_valid[end - 1] - cumsum_valid[seg_start]
                    )
                    if diff_len == 0:
                        continue
                    neg_count = int(
                        cumsum_neg[end - 1] - cumsum_neg[seg_start]
                    )
                    # quantile 线性插值的分位位置
                    j = int(q_thr * (diff_len - 1))
                    if neg_count <= j:
                        # 排序后 x[j] >= 0 → quantile >= 0
                        uptrend = True
                        break
                    if neg_count > j + 1:
                        # 排序后 x[j] 和 x[j+1] 都 < 0 → quantile < 0
                        continue
                    # 边界: neg_count == j + 1，需精确插值
                    diffs = np.diff(bbi[seg_start:end])
                    diffs = diffs[~np.isnan(diffs)]
                    if np.quantile(diffs, q_thr) >= 0:
                        uptrend = True
                        break
                if not uptrend:
                    continue

                # 条件 2: KDJ 超卖
                j_today = j_vals[idx]
                j_window = j_vals[max(0, end - max_w):end]
                j_window_clean = j_window[~np.isnan(j_window)]
                if len(j_window_clean) == 0:
                    continue
                j_quantile = float(
                    np.quantile(j_window_clean, self.j_q_threshold)
                )
                if not (j_today < self.j_threshold or j_today <= j_quantile):
                    continue

                # 条件 3: DIF > 0
                if dif_vals[idx] <= 0:
                    continue

                code_signals.append(day)

            if code_signals:
                signals[code] = code_signals

        return signals

    def _check_bbi_uptrend_fast(self, bbi_seg: np.ndarray) -> bool:
        """
        快速版 BBI 上升趋势检查，直接操作 numpy 数组。

        数学等价性：归一化后的一阶差分 diff(seg/seg[0]) 的分位数符号
        等于未归一化的一阶差分 diff(seg) 的分位数符号（因为 seg[0] > 0）。

        Parameters
        ----------
        bbi_seg : np.ndarray
            BBI 指标值片段（可含 NaN）

        Returns
        -------
        bool
            是否满足 BBI 上升趋势条件
        """
        # 去掉 NaN
        valid = bbi_seg[~np.isnan(bbi_seg)]
        if len(valid) < self.bbi_min_window:
            return False

        longest = min(len(valid), self.max_window)

        for w in range(longest, self.bbi_min_window - 1, -1):
            seg = valid[-w:]
            if seg[0] <= 0:
                continue
            diffs = np.diff(seg)
            if np.quantile(diffs, self.bbi_q_threshold) >= 0:
                return True
        return False

    def get_sell_signal(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str]:
        """
        卖出策略：跌破 BBI 且 DIF 转弱时离场
        """
        if len(history) < 20:
            return False, ""

        hist = history.tail(self.max_window + 20).copy()
        hist["BBI"] = compute_bbi(hist)
        hist["DIF"] = compute_dif(hist)

        close_price = float(current_bar["close"])
        bbi_value = float(hist["BBI"].iloc[-1])
        dif_value = float(hist["DIF"].iloc[-1])

        if close_price < bbi_value and dif_value <= 0:
            return True, f"策略卖出: 跌破BBI且DIF<=0 ({close_price:.2f} < {bbi_value:.2f})"
        return False, ""
