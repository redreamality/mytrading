from __future__ import annotations


DEV_WINDOWS = (
    ("dev1_2024h1", "2024-01-01", "2024-08-31", "震荡修复"),
    ("dev2_2024h2_2025h1", "2024-09-01", "2025-04-30", "快速牛市与震荡"),
)


VALIDATION_WINDOWS = (
    ("holdout_2025h2", "2025-05-01", "2025-12-31", "独立留出"),
    ("audit_bull_2020", "2020-04-01", "2021-02-28", "牛市"),
    ("audit_bear_2021_2022", "2021-03-01", "2022-04-30", "熊市"),
    ("audit_bear_2022", "2022-05-01", "2022-10-31", "熊市与反弹"),
    ("audit_mixed_2023", "2023-01-01", "2023-12-31", "震荡偏弱"),
    ("audit_2026ytd", "2026-01-01", "2026-07-14", "近期样本"),
)


ENTRY_PARAMS = {
    "lookback_days": 120,
    "min_white_above_days": 20,
    "stop_tick_buffer": 0.05,
    "white_exit_min_profit": 0.03,
}


PROFILES = {
    "buy_close_stop_only": {
        "stop_anchor": "buy_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.0,
        "white_exit_confirm_days": 0,
    },
    "buy_close_white1": {
        "stop_anchor": "buy_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.0,
        "white_exit_confirm_days": 1,
    },
    "buy_close_fly5_3_white1": {
        "stop_anchor": "buy_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.05,
        "fly_pullback_pct": 0.03,
        "fly_trim_ratio": 0.5,
        "white_exit_confirm_days": 1,
    },
    "buy_close_fly8_5_white1": {
        "stop_anchor": "buy_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.5,
        "white_exit_confirm_days": 1,
    },
    "buy_close_fly8_5_white2": {
        "stop_anchor": "buy_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.5,
        "white_exit_confirm_days": 2,
    },
    "signal_close_fly8_5_white1": {
        "stop_anchor": "signal_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.5,
        "white_exit_confirm_days": 1,
    },
    "buy_low_fly8_5_white1": {
        "stop_anchor": "buy_bar",
        "stop_use_close": False,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.5,
        "white_exit_confirm_days": 1,
    },
    "signal_low_fly8_5_white1": {
        "stop_anchor": "signal_bar",
        "stop_use_close": False,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.5,
        "white_exit_confirm_days": 1,
    },
}


def profile_params(name: str) -> dict[str, object]:
    return {**ENTRY_PARAMS, **PROFILES[name]}


def select_windows(stage: str, raw: str) -> list[tuple[str, str, str, str]]:
    candidates = list(DEV_WINDOWS if stage == "dev" else VALIDATION_WINDOWS)
    if stage == "all":
        candidates = [*DEV_WINDOWS, *VALIDATION_WINDOWS]
    selected = {item.strip() for item in raw.split(",") if item.strip()}
    return [window for window in candidates if not selected or window[0] in selected]


def select_profiles(raw: str) -> list[str]:
    selected = [item.strip() for item in raw.split(",") if item.strip()]
    names = selected or list(PROFILES)
    unknown = set(names) - set(PROFILES)
    if unknown:
        raise ValueError(f"unknown profiles: {sorted(unknown)}")
    return names
