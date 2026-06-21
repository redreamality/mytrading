from __future__ import annotations

import pandas as pd

from mytrading.strategies.base_methods import base_get_entry_context


def big_bullish_trade_profile(entry_confirm_days: int) -> dict[str, object]:
    return {
        "universe": "A股日线股票池，由长阳确认、知行线条件和承接确认过滤。",
        "holding_profile": "偏底部放量确认，没涨优先减仓。",
        "target_weight": 0.2,
        "signal_family": "B2",
        "entry_confirm_days": entry_confirm_days,
    }


def big_bullish_entry_context(hist: pd.DataFrame, entry_confirm_days: int) -> dict:
    context = base_get_entry_context(hist)
    signal_idx = len(hist) - entry_confirm_days - 1
    if entry_confirm_days > 0 and signal_idx >= 0:
        signal = hist.iloc[signal_idx]
        context.update({
            "violent_k_signal_date": str(pd.Timestamp(signal["date"]).date()),
            "violent_k_signal_low": float(signal["low"]),
            "violent_k_signal_close": float(signal["close"]),
            "entry_confirm_days": entry_confirm_days,
        })
    context.update(_big_bullish_lifecycle_context())
    return context


def _big_bullish_lifecycle_context() -> dict[str, object]:
    return {
        "signal_family": "B2",
        "use_zhixing_lifecycle": True,
        "patience_days": 2,
        "no_rise_action": "trim",
        "no_rise_trim_ratio": 0.5,
        "fly_activate_profit": 0.05,
        "fly_pullback_pct": 0.03,
        "fly_trim_ratio": 0.5,
        "s1_volume_ratio": 2.0,
        "s1_drop_pct": 0.03,
        "drip_trim_ratio": 0.33,
    }
