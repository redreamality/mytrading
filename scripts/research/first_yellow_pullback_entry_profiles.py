from __future__ import annotations

from first_yellow_pullback_research_profiles import ENTRY_PARAMS, PROFILES


ENTRY_QUALITY_PROFILES = {
    "entry_base20": {},
    "entry_reclaim1": {"max_reclaim_days": 1},
    "entry_reclaim1_breach3": {
        "max_reclaim_days": 1,
        "max_touch_breach_pct": 0.03,
    },
    "entry_reclaim1_yellow_flat5": {
        "max_reclaim_days": 1,
        "yellow_slope_days": 5,
        "min_yellow_slope_pct": 0.0,
    },
    "entry_reclaim1_breach3_yellow_flat5": {
        "max_reclaim_days": 1,
        "max_touch_breach_pct": 0.03,
        "yellow_slope_days": 5,
        "min_yellow_slope_pct": 0.0,
    },
    "entry_mature40_reclaim1_breach3_yellow_flat5": {
        "min_white_above_days": 40,
        "max_reclaim_days": 1,
        "max_touch_breach_pct": 0.03,
        "yellow_slope_days": 5,
        "min_yellow_slope_pct": 0.0,
    },
}


def entry_quality_params(name: str) -> dict[str, object]:
    return {
        **ENTRY_PARAMS,
        **ENTRY_QUALITY_PROFILES[name],
        **PROFILES["buy_close_fly5_3_white1"],
    }
