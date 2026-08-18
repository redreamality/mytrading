from __future__ import annotations


ENTRY_PARAMS = {
    "lookback_days": 120,
    "min_white_above_days": 20,
    "stop_tick_buffer": 0.05,
    "yellow_exit_confirm_days": 2,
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
    "buy_close_white0pct": {
        "stop_anchor": "buy_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.0,
        "white_exit_min_profit": 0.0,
        "white_exit_confirm_days": 1,
    },
    "buy_close_white1pct": {
        "stop_anchor": "buy_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.0,
        "white_exit_min_profit": 0.01,
        "white_exit_confirm_days": 1,
    },
    "buy_close_white5pct": {
        "stop_anchor": "buy_bar",
        "stop_use_close": True,
        "fly_activate_profit": 0.08,
        "fly_pullback_pct": 0.05,
        "fly_trim_ratio": 0.0,
        "white_exit_min_profit": 0.05,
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
    "buy_low_fly5_3_white1": {
        "stop_anchor": "buy_bar",
        "stop_use_close": False,
        "fly_activate_profit": 0.05,
        "fly_pullback_pct": 0.03,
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


def select_profiles(raw: str) -> list[str]:
    selected = [item.strip() for item in raw.split(",") if item.strip()]
    names = selected or list(PROFILES)
    unknown = set(names) - set(PROFILES)
    if unknown:
        raise ValueError(f"unknown profiles: {sorted(unknown)}")
    return names
