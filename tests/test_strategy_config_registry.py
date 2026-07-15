from __future__ import annotations

from mytrading.config import create_strategy_from_config, load_strategies_config
from mytrading.strategies import get_strategy, list_strategies


def test_all_configured_strategies_are_registered() -> None:
    configured = set(load_strategies_config())
    registered = set(list_strategies())

    assert configured <= registered


def test_b2_quality_research_strategies_are_configured_disabled() -> None:
    config = load_strategies_config()
    names = {
        "zhixing_b2_eager_double30",
        "zhixing_b2_eager_active_market",
        "zhixing_b2_eager_double30_active",
        "zhixing_b2_quality_suite",
    }

    assert names <= set(config)
    for name in names:
        assert config[name]["enabled"] is False


def test_current_main_candidates_are_enabled_from_config() -> None:
    config = load_strategies_config()

    assert config["bbi_kdj_line_lifecycle"]["enabled"] is True
    assert config["zhixing_b2_key_k"]["enabled"] is True


def test_first_yellow_pullback_is_configured_disabled() -> None:
    config = load_strategies_config()

    assert config["zhixing_first_yellow_pullback"]["enabled"] is False
    params = config["zhixing_first_yellow_pullback"]["params"]
    assert params["lookback_days"] == 120
    assert params["min_white_above_days"] == 20
    assert params["stop_anchor"] == "buy_bar"
    assert params["fly_activate_profit"] == 0.08
    assert params["fly_trim_ratio"] == 0.0
    assert params["yellow_exit_confirm_days"] == 2
    assert params["white_exit_confirm_days"] == 1
    assert params["score_profile"] == "duration"
    gate = config["zhixing_first_yellow_pullback"]["red_layer_gate"]
    assert gate["enabled"] is True
    assert gate["bull_start_threshold"] == 0.055
    assert gate["bear_start_threshold"] == -0.015
    strategy = create_strategy_from_config("zhixing_first_yellow_pullback")
    assert strategy.lookback_days == 120
    assert strategy.min_white_above_days == 20
    assert strategy.stop_anchor == "buy_bar"
    assert strategy.yellow_exit_confirm_days == 2


def test_red_layer_gate_is_configurable_for_target_strategies() -> None:
    config = load_strategies_config()
    names = {
        "bbi_kdj_line_lifecycle",
        "zhixing_b2",
        "zhixing_b2_parallel",
        "zhixing_b2_eager_move",
        "zhixing_b2_eager_double30",
        "zhixing_b2_quality_suite",
        "zhixing_brick_turn",
        "zhixing_b2_key_k",
        "zhixing_first_yellow_pullback",
    }

    for name in names:
        gate = config[name]["red_layer_gate"]
        assert gate["enabled"] is (name in {"bbi_kdj_line_lifecycle", "zhixing_first_yellow_pullback"})
        assert gate["source"] == "0amv"


def test_bbi_kdj_line_lifecycle_enables_line_defense() -> None:
    strategy = get_strategy("bbi_kdj_line_lifecycle")

    assert strategy.name == "bbi_kdj_line_lifecycle"
    assert strategy.get_entry_context(_minimal_frame())["use_line_defense_lifecycle"] is True


def test_bbi_kdj_exit_parameters_load_from_config() -> None:
    strategy = create_strategy_from_config("bbi_kdj_line_lifecycle")
    context = strategy.get_entry_context(_minimal_frame())

    assert context["post_rise_exit_activate_profit"] == 0.03
    assert context["patience_days"] == 5
    assert strategy.entry_low_stop_tick_buffer == 0.05
    assert strategy.s1_lookback_days == 5


def test_big_bullish_config_uses_stable_signal_close_entry() -> None:
    strategy = create_strategy_from_config("big_bullish")

    assert strategy.entry_confirm_days == 0
    assert strategy.entry_low_buffer == 0.98
    assert strategy.entry_volume_max_ratio is None


def _minimal_frame():
    import pandas as pd

    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=5).date,
            "open": [10.0] * 5,
            "high": [10.5] * 5,
            "low": [9.8] * 5,
            "close": [10.2] * 5,
            "volume": [1000.0] * 5,
        }
    )
