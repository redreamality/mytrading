from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date

import numpy as np
import pandas as pd

from mytrading.factors import build_zhixing_uptrend_snapshot
import mytrading.strategies.bbi_kdj_metadata as metadata
from mytrading.strategies.bbi_kdj import BBIKDJStrategy
from mytrading.strategies.bbi_kdj_line_precompute import (
    precompute_bbi_kdj_line_lifecycle_signals,
)
from mytrading.strategies.registry import register
from mytrading.strategies.stable_lady_s1_guard import has_recent_s1_before_selection


@dataclass(frozen=True)
class LineLifecycleEntrySnapshot:
    passed: bool
    bbi_flat_or_up: bool
    near_bbi: bool
    kdj_ok: bool
    white_above_yellow: bool
    close_above_yellow: bool


@register("bbi_kdj_line_lifecycle")
class BBIKDJLineLifecycleStrategy(BBIKDJStrategy):
    description = "少妇战法线生命周期版：B1当日形态 + 黄白线趋势 + 白线黄线生命周期防线"

    def _prepare_history(self, hist: pd.DataFrame) -> pd.DataFrame:
        return hist

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        snapshot = self._build_line_entry_snapshot(hist)
        return snapshot.passed and not has_recent_s1_before_selection(hist, lookback_days=self.s1_lookback_days)

    def precompute_signals(
        self,
        data: dict[str, pd.DataFrame],
        trading_days: list[date],
    ) -> dict[str, list[date]] | None:
        return precompute_bbi_kdj_line_lifecycle_signals(
            data,
            trading_days,
            j_threshold=self.j_threshold,
            bbi_near_pct=self.bbi_near_pct,
            bbi_flat_tolerance_pct=self.bbi_flat_tolerance_pct,
            s1_lookback_days=self.s1_lookback_days,
        )

    def get_signal_rationale(self, hist: pd.DataFrame) -> list[str]:
        b1 = self._build_factor(hist)
        line = build_zhixing_uptrend_snapshot(hist)
        return [
            f"BBI方向 {b1.bbi_direction}，收盘价 {b1.close_price:.2f} 距 BBI {b1.bbi_value:.2f} 为 {b1.bbi_distance_pct:.2%}。",
            f"KDJ J 值 {b1.j_value:.2f}，硬门槛 13；DIF {b1.dif_value:.3f} 仅作排序参考。",
            f"黄白线趋势：白线在黄线上方={line.white_above_yellow}，收盘在黄线上方={line.close_above_yellow}。",
            "60日价格范围、60日前高盈亏比与长窗口BBI上行仅保留为诊断字段，不再作为入场硬过滤。",
        ]

    def get_signal_score(self, hist: pd.DataFrame) -> float:
        b1 = self._build_factor(hist)
        pullback_score = max(0.0, 1 - abs(b1.bbi_distance_pct)) * 10 if np.isfinite(b1.bbi_distance_pct) else 0.0
        j_score = max(0.0, 13 - b1.j_value) if np.isfinite(b1.j_value) else 0.0
        rr_score = min(max(b1.reward_risk, 0.0), 8.0) if np.isfinite(b1.reward_risk) else 0.0
        dif_score = max(b1.dif_value, 0.0) * 10 if np.isfinite(b1.dif_value) else 0.0
        line_bonus = 2.0 if self._build_line_entry_snapshot(hist).passed else 0.0
        return pullback_score + j_score + rr_score + dif_score + line_bonus + metadata.fill_pit_score_bonus(hist)

    def get_factor_hits(self, hist: pd.DataFrame) -> list[str]:
        snapshot = self._build_line_entry_snapshot(hist)
        hits = ["B1_LINE_LIFECYCLE_SETUP"] if snapshot.passed else []
        if snapshot.bbi_flat_or_up:
            hits.append("BBI_FLAT_OR_UP")
        if snapshot.near_bbi:
            hits.append("PRICE_NEAR_BBI")
        if snapshot.kdj_ok:
            hits.append("KDJ_J_LE_13")
        if snapshot.white_above_yellow:
            hits.append("ZX_WHITE_ABOVE_YELLOW")
        if snapshot.close_above_yellow:
            hits.append("CLOSE_ABOVE_ZX_YELLOW")
        return hits + metadata.fill_pit_factor_hits(hist)

    def get_factor_snapshots(self, hist: pd.DataFrame) -> dict[str, object]:
        b1 = self._build_factor(hist)
        line = build_zhixing_uptrend_snapshot(hist)
        entry = self._build_line_entry_snapshot(hist)
        return {
            "b1_setup": asdict(b1),
            "zhixing_uptrend": asdict(line),
            "line_lifecycle_entry": {
                **asdict(entry),
                "sixty_day_filters_removed": True,
                "diagnostic_range_ok": b1.range_ok,
                "diagnostic_bbi_ok": b1.bbi_ok,
                "diagnostic_reward_risk_ok": b1.reward_risk_ok,
            },
            **metadata.fill_pit_factor_snapshots(hist),
        }

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = super().get_entry_context(hist)
        context["use_line_defense_lifecycle"] = True
        return context

    def _build_line_entry_snapshot(self, hist: pd.DataFrame) -> LineLifecycleEntrySnapshot:
        b1 = self._build_factor(hist)
        line = build_zhixing_uptrend_snapshot(hist)
        passed = bool(b1.bbi_flat_or_up and b1.near_bbi and b1.kdj_ok and line.passed)
        return LineLifecycleEntrySnapshot(
            passed=passed,
            bbi_flat_or_up=b1.bbi_flat_or_up,
            near_bbi=b1.near_bbi,
            kdj_ok=b1.kdj_ok,
            white_above_yellow=line.white_above_yellow,
            close_above_yellow=line.close_above_yellow,
        )
