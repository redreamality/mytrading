"""
InstAccumulationStrategy - 中小机构建仓法（最小可用版）
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from mytrading.stoploss import (
    CompositeStopLoss,
    OpenPriceStopLoss,
    PositionInfo,
    PriceStopLoss,
    S1StopLoss,
    TimeStopLoss,
)
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.registry import register


@register("inst_accumulation")
class InstAccumulationStrategy(StrategyBase):
    """
    中小机构建仓法（主路径）：
    1) 周线过滤（趋势+量能）
    2) 日线B1触发（回调后放量阳线）
    3) 组合止损（价格/时间/S1/开盘/MA）
    4) 放飞止盈（可选）
    """

    name = "inst_accumulation"
    description = "中小机构建仓法（周线过滤 + 日线B1 + 分级止损）"

    def __init__(
        self,
        *,
        weekly_fast: int = 5,
        weekly_slow: int = 10,
        weekly_slope_weeks: int = 3,
        weekly_volume_window: int = 20,
        weekly_spike_lookback: int = 26,
        weekly_spike_ratio: float = 1.8,
        daily_pullback_window: int = 20,
        daily_pullback_pct: float = 0.03,
        daily_volume_ratio: float = 1.2,
        min_history_days: int = 120,
        # 止损与放飞参数
        price_stop_buffer: float = 0.01,
        time_stop_days: int = 3,
        time_stop_min_profit: float = 0.0,
        s1_volume_ratio: float = 2.0,
        s1_drop_pct: float = 0.03,
        ma_stop_period: int = 20,
        white_line_ma_period: int = 20,
        enable_trailing: bool = True,
        trail_activate_profit: float = 0.05,
        trail_pullback_pct: float = 0.03,
    ) -> None:
        self.weekly_fast = weekly_fast
        self.weekly_slow = weekly_slow
        self.weekly_slope_weeks = weekly_slope_weeks
        self.weekly_volume_window = weekly_volume_window
        self.weekly_spike_lookback = weekly_spike_lookback
        self.weekly_spike_ratio = weekly_spike_ratio
        self.daily_pullback_window = daily_pullback_window
        self.daily_pullback_pct = daily_pullback_pct
        self.daily_volume_ratio = daily_volume_ratio
        self.min_history_days = min_history_days

        # 需要两类长度：
        # 1) 最小信号长度（不宜太高，否则长期无交易）
        # 2) 指标计算窗口（用于 tail 截断，避免历史无限增长）
        self._min_signal_bars = min_history_days
        self._history_tail = max(
            min_history_days,
            (weekly_spike_lookback + weekly_volume_window) * 5 + 10,
        )

        super().__init__(
            weekly_fast=weekly_fast,
            weekly_slow=weekly_slow,
            weekly_slope_weeks=weekly_slope_weeks,
            weekly_volume_window=weekly_volume_window,
            weekly_spike_lookback=weekly_spike_lookback,
            weekly_spike_ratio=weekly_spike_ratio,
            daily_pullback_window=daily_pullback_window,
            daily_pullback_pct=daily_pullback_pct,
            daily_volume_ratio=daily_volume_ratio,
            min_history_days=min_history_days,
            price_stop_buffer=price_stop_buffer,
            time_stop_days=time_stop_days,
            time_stop_min_profit=time_stop_min_profit,
            s1_volume_ratio=s1_volume_ratio,
            s1_drop_pct=s1_drop_pct,
            ma_stop_period=ma_stop_period,
            white_line_ma_period=white_line_ma_period,
            enable_trailing=enable_trailing,
            trail_activate_profit=trail_activate_profit,
            trail_pullback_pct=trail_pullback_pct,
        )

    def _validate_params(self) -> None:
        int_params = {
            "weekly_fast": self.weekly_fast,
            "weekly_slow": self.weekly_slow,
            "weekly_slope_weeks": self.weekly_slope_weeks,
            "weekly_volume_window": self.weekly_volume_window,
            "weekly_spike_lookback": self.weekly_spike_lookback,
            "daily_pullback_window": self.daily_pullback_window,
            "min_history_days": self.min_history_days,
        }
        for k, v in int_params.items():
            if int(v) < 1:
                raise ValueError(f"{k} must be >= 1")

        if self.weekly_fast > self.weekly_slow:
            raise ValueError("weekly_fast should be <= weekly_slow")
        if not (0 < float(self.weekly_spike_ratio)):
            raise ValueError("weekly_spike_ratio must be > 0")
        if not (0 < float(self.daily_pullback_pct) < 1):
            raise ValueError("daily_pullback_pct must be in (0, 1)")
        if not (0 < float(self.daily_volume_ratio)):
            raise ValueError("daily_volume_ratio must be > 0")

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days=None,
    ) -> dict[str, list] | None:
        # 先走 fallback，确保与基类 select() 行为一致。
        return None

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        required = {"date", "open", "high", "low", "close", "volume"}
        if hist.empty or not required.issubset(hist.columns):
            return hist
        out = hist.copy()
        out["date"] = pd.to_datetime(out["date"], errors="coerce")
        out = out.dropna(subset=["date"]).sort_values("date")
        return out.tail(self._history_tail)

    @staticmethod
    def _to_weekly(hist: pd.DataFrame) -> pd.DataFrame:
        """将日线聚合成周线（W-FRI），用于周线格局过滤。"""
        weekly = (
            hist.set_index("date")
            .resample("W-FRI")
            .agg(
                {
                    "open": "first",
                    "high": "max",
                    "low": "min",
                    "close": "last",
                    "volume": "sum",
                }
            )
            .dropna(subset=["close"])
            .reset_index()
        )
        return weekly

    def _weekly_filter(self, hist: pd.DataFrame) -> bool:
        weekly = self._to_weekly(hist)
        min_weeks = max(
            self.weekly_slow + self.weekly_slope_weeks + 1,
            self.weekly_volume_window,
        )
        if len(weekly) < min_weeks:
            return False

        close = weekly["close"]
        ema_fast = close.ewm(span=self.weekly_fast, adjust=False).mean()
        ema_slow = close.ewm(span=self.weekly_slow, adjust=False).mean()

        # 周线方向：允许回调到快线下方，但不能跌破慢线
        if not (
            float(close.iloc[-1]) >= float(ema_slow.iloc[-1])
            and float(ema_fast.iloc[-1]) >= float(ema_slow.iloc[-1])
        ):
            return False
        slope_ref = float(ema_slow.iloc[-1 - self.weekly_slope_weeks])
        if float(ema_slow.iloc[-1]) <= slope_ref:
            return False

        # 大资金布局代理：近 lookback 周出现倍量周
        min_periods = max(5, self.weekly_volume_window // 2)
        vol_ma = weekly["volume"].rolling(
            self.weekly_volume_window,
            min_periods=min_periods,
        ).mean().shift(1)
        recent_weekly = weekly.tail(self.weekly_spike_lookback)
        recent_vol_ma = vol_ma.tail(len(recent_weekly))
        vol_ratio = recent_weekly["volume"] / recent_vol_ma
        has_spike = bool((vol_ratio >= self.weekly_spike_ratio).fillna(False).any())
        return has_spike

    def _daily_b1_trigger(self, hist: pd.DataFrame) -> bool:
        # 需要最近窗口 + 5 日量能参考
        if len(hist) < self.daily_pullback_window + 6:
            return False

        today = hist.iloc[-1]
        prev = hist.iloc[-2]
        ref = hist.tail(self.daily_pullback_window + 1)
        recent_high = float(ref["high"].iloc[:-1].max())
        if recent_high <= 0:
            return False

        close_today = float(today["close"])
        open_today = float(today["open"])
        close_prev = float(prev["close"])

        pullback = (recent_high - close_today) / recent_high
        if pullback < self.daily_pullback_pct:
            return False

        # 回撤后阳线反包 + 当日量能放大
        if not (close_today > open_today and close_today > close_prev):
            return False
        vol_ref = float(hist["volume"].iloc[-6:-1].mean())
        if vol_ref <= 0:
            return False
        vol_ratio = float(today["volume"]) / vol_ref
        return vol_ratio >= self.daily_volume_ratio

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        required = {"date", "open", "high", "low", "close", "volume"}
        if hist is None or hist.empty or not required.issubset(hist.columns):
            return False
        if len(hist) < self._min_signal_bars:
            return False
        return self._weekly_filter(hist) and self._daily_b1_trigger(hist)

    def build_stop_loss(self) -> CompositeStopLoss:
        # 硬止损：价格/时间/开盘价。S1 与白线结束由策略卖出信号控制。
        parts: list[Any] = [
            PriceStopLoss(
                buffer_pct=float(self.params.get("price_stop_buffer", 0.01)),
                use_close=True,
            ),
            TimeStopLoss(
                max_days=int(self.params.get("time_stop_days", 3)),
                min_profit=float(self.params.get("time_stop_min_profit", 0.0)),
            ),
            OpenPriceStopLoss(use_close=True),
        ]
        return CompositeStopLoss(parts)

    def get_stop_loss(self):
        return self.build_stop_loss()

    def get_profit_runner(self):
        # 放飞由策略级卖出信号控制成“减半仓”，不走统一全平逻辑
        return None

    def _should_take_partial_profit(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str]:
        if not bool(self.params.get("enable_trailing", True)):
            return False, ""

        if history.empty:
            return False, ""
        if history["date"].dtype == "object":
            held_history = history[history["date"] >= position.buy_date]
        else:
            held_history = history[history["date"] >= pd.Timestamp(position.buy_date)]
        if held_history.empty:
            return False, ""

        activate_profit = float(self.params.get("trail_activate_profit", 0.05))
        pullback_pct = float(self.params.get("trail_pullback_pct", 0.03))
        peak_price = float(held_history["high"].max())
        activation_price = position.buy_price * (1 + activate_profit)
        if peak_price < activation_price:
            return False, ""

        close_price = float(current_bar["close"])
        trail_price = peak_price * (1 - pullback_pct)
        if close_price < trail_price:
            return (
                True,
                f"放飞触发: {close_price:.2f} < {trail_price:.2f} "
                f"(峰值{peak_price:.2f}, 回撤{pullback_pct:.1%})",
            )
        return False, ""

    def _white_line_exit(
        self,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str]:
        period = int(self.params.get("white_line_ma_period", self.params.get("ma_stop_period", 20)))
        if len(history) < period:
            return False, ""
        white_line = float(history["close"].iloc[-period:].mean())
        close_price = float(current_bar["close"])
        if close_price < white_line:
            return True, f"白线结束全卖: {close_price:.2f} < MA{period} {white_line:.2f}"
        return False, ""

    def _s1_exit(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str]:
        s1 = S1StopLoss(
            volume_ratio=float(self.params.get("s1_volume_ratio", 2.0)),
            drop_pct=float(self.params.get("s1_drop_pct", 0.03)),
        )
        hit, reason = s1.should_exit(position, current_bar, history)
        if hit:
            return True, f"S1全卖: {reason}"
        return False, ""

    def get_sell_signal(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str] | tuple[bool, str, float]:
        # 规则：放飞只卖一半；剩余仓位到白线结束或出现 S1 才全卖。
        partial_taken = bool(position.entry_context.get("partial_taken", False))

        # S1 出现，直接全卖
        hit_s1, s1_reason = self._s1_exit(position, current_bar, history)
        if hit_s1:
            return True, s1_reason, 1.0

        if not partial_taken:
            hit_partial, partial_reason = self._should_take_partial_profit(position, current_bar, history)
            if hit_partial:
                position.entry_context["partial_taken"] = True
                return True, f"放飞减半: {partial_reason}", 0.5
            return False, ""

        # 已放飞后，白线结束才全卖
        hit_white, white_reason = self._white_line_exit(current_bar, history)
        if hit_white:
            return True, white_reason, 1.0
        return False, ""
