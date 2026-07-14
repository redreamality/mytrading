from __future__ import annotations

from first_yellow_pullback_entry_profiles import ENTRY_QUALITY_PROFILES
from first_yellow_pullback_research_profiles import ENTRY_PARAMS, PROFILES


REGIME_PROFILES = {
    "base_no_gate": {"entry": "entry_base20", "block_regimes": []},
    "base_block_bear": {"entry": "entry_base20", "block_regimes": ["bear"], "bull": 0.04, "bear": -0.023},
    "base_bear15": {"entry": "entry_base20", "block_regimes": ["bear"], "bull": 0.04, "bear": -0.015},
    "base_bear10": {"entry": "entry_base20", "block_regimes": ["bear"], "bull": 0.04, "bear": -0.01},
    "base_bull3_bear15": {"entry": "entry_base20", "block_regimes": ["bear"], "bull": 0.03, "bear": -0.015},
    "base_bull5_bear15": {"entry": "entry_base20", "exit": "buy_close_fly5_3_white1", "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_close8_5": {"entry": "entry_base20", "exit": "buy_close_fly8_5_white1", "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_low5_3": {"entry": "entry_base20", "exit": "buy_low_fly5_3_white1", "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_low8_5": {"entry": "entry_base20", "exit": "buy_low_fly8_5_white1", "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white1": {"entry": "entry_base20", "exit": "buy_close_white1", "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white1_score_reclaim": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"score_profile": "reclaim"}, "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white1_score_balanced": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"score_profile": "balanced"}, "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white1_score_early": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"score_profile": "early"}, "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull6_bear15_white1": {"entry": "entry_base20", "exit": "buy_close_white1", "block_regimes": ["bear"], "bull": 0.06, "bear": -0.015},
    "bull525_bear15_white1": {"entry": "entry_base20", "exit": "buy_close_white1", "block_regimes": ["bear"], "bull": 0.0525, "bear": -0.015},
    "bull550_bear15_white1": {"entry": "entry_base20", "exit": "buy_close_white1", "block_regimes": ["bear"], "bull": 0.055, "bear": -0.015},
    "bull575_bear15_white1": {"entry": "entry_base20", "exit": "buy_close_white1", "block_regimes": ["bear"], "bull": 0.0575, "bear": -0.015},
    "bull6_bear15_white1_score_reclaim": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"score_profile": "reclaim"}, "block_regimes": ["bear"], "bull": 0.06, "bear": -0.015},
    "bull6_bear15_white1_score_balanced": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"score_profile": "balanced"}, "block_regimes": ["bear"], "bull": 0.06, "bear": -0.015},
    "bull7_bear15_white1": {"entry": "entry_base20", "exit": "buy_close_white1", "block_regimes": ["bear"], "bull": 0.07, "bear": -0.015},
    "bull8_bear15_white1": {"entry": "entry_base20", "exit": "buy_close_white1", "block_regimes": ["bear"], "bull": 0.08, "bear": -0.015},
    "bull5_bear15_white0pct": {"entry": "entry_base20", "exit": "buy_close_white0pct", "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white1pct": {"entry": "entry_base20", "exit": "buy_close_white1pct", "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white5pct": {"entry": "entry_base20", "exit": "buy_close_white5pct", "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white3_buf0": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"stop_tick_buffer": 0.0}, "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white3_buf1": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"stop_tick_buffer": 0.01}, "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white3_buf3": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"stop_tick_buffer": 0.03}, "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "bull5_bear15_white3_buf10": {"entry": "entry_base20", "exit": "buy_close_white1", "overrides": {"stop_tick_buffer": 0.10}, "block_regimes": ["bear"], "bull": 0.05, "bear": -0.015},
    "reclaim1_block_bear": {"entry": "entry_reclaim1", "block_regimes": ["bear"], "bull": 0.04, "bear": -0.023},
}


def regime_profile_params(name: str) -> dict[str, object]:
    definition = REGIME_PROFILES[name]
    return {
        **ENTRY_PARAMS,
        **ENTRY_QUALITY_PROFILES[definition["entry"]],
        **PROFILES[definition.get("exit", "buy_close_fly5_3_white1")],
        **definition.get("overrides", {}),
    }
