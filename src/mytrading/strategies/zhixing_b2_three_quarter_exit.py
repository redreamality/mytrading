from __future__ import annotations

import pandas as pd

from mytrading.factors import build_three_quarter_yin_volume_snapshot
from mytrading.strategies.registry import register
from mytrading.strategies.zhixing_blue_factor_strategies import ZhixingB2Strategy
from mytrading.stoploss import PositionInfo


@register("zhixing_b2_three_quarter_exit")
class ZhixingB2ThreeQuarterExitStrategy(ZhixingB2Strategy):
    description = "知行B2：确认阳线 + 四分之三阴量线退出"

    def get_sell_signal(
        self,
        position: PositionInfo,
        current_bar: pd.Series,
        history: pd.DataFrame,
    ) -> tuple[bool, str] | tuple[bool, str, float]:
        if not _pattern_after_entry(position, history):
            return super().get_sell_signal(position, current_bar, history)
        snapshot = build_three_quarter_yin_volume_snapshot(history)
        if not snapshot.triggered:
            return super().get_sell_signal(position, current_bar, history)
        return (
            True,
            "四分之三阴量线: "
            f"跌幅 {snapshot.decline_pct:.2%}，"
            f"量比 {snapshot.volume_to_breakout_ratio:.2f}",
            1.0,
        )


def _pattern_after_entry(position: PositionInfo, history: pd.DataFrame) -> bool:
    if history.empty or len(history) < 2:
        return False
    prior_date = pd.Timestamp(history["date"].iloc[-2]).date()
    return prior_date >= position.buy_date
