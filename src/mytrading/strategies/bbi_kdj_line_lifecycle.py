from __future__ import annotations

import pandas as pd

from mytrading.strategies.bbi_kdj import BBIKDJStrategy
from mytrading.strategies.registry import register


@register("bbi_kdj_line_lifecycle")
class BBIKDJLineLifecycleStrategy(BBIKDJStrategy):
    description = "少妇战法线生命周期版：B1 + BBI/KDJ + 白线黄线生命周期防线"

    def get_entry_context(self, hist: pd.DataFrame) -> dict:
        context = super().get_entry_context(hist)
        context["use_line_defense_lifecycle"] = True
        return context
