from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np


def _load_module(filename: str):
    path = Path("scripts/research").joinpath(filename).resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_scoreboard_sources_include_base_cash() -> None:
    module = _load_module("summarize_keyk_tail_candidate_scoreboard.py")

    assert any(name == "base_cash" for name, _path in module.SOURCES)
    assert any(name == "base_cash_lowbase" for name, _path in module.SOURCES)
    assert any(name == "base_cash_cond_guard" for name, _path in module.SOURCES)


def test_profile_export_parses_base_cash_params() -> None:
    module = _load_module("export_keyk_tail_candidate_profiles.py")

    params = module._parameters("cashbase_d10_g3_zz500_ret60_ge0_tail10_add8_boost5_base55")

    assert params["observe_days"] == 10
    assert params["min_follow_gain"] == 0.03
    assert params["regime_rule"] == "zz500_ret60_ge0"
    assert params["tail_weight"] == 0.10
    assert params["addon_weight"] == 0.08
    assert params["boost_weight"] == 0.05
    assert params["base_weight"] == 0.55
    assert params["cash_weight"] == 0.22
    assert params["guard_rule"] == "all"

    guarded = module._parameters("cashbaseguard_amount_lte33_if_zz500_ret60_ge5_d10_g3_zz500_ret60_ge0_tail10_add8_boost5_base25")

    assert guarded["guard_rule"] == "amount_lte33_if_zz500_ret60_ge5"
    assert guarded["base_weight"] == 0.25
    assert guarded["cash_weight"] == 0.52


def test_promotion_audit_defaults_include_base_cash_robustness() -> None:
    module = _load_module("audit_keyk_tail_profile_promotion.py")

    assert "keyk_tail_addon_boost_base_cash_candidate_robustness/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE
    assert "keyk_tail_addon_boost_base_cash_candidate_robustness/downside_concentration.csv" in module.DEFAULT_DOWNSIDE
    assert "keyk_tail_addon_boost_base_cash_candidate_robustness_12m/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE
    assert "keyk_tail_addon_boost_base_cash_lowbase_robustness/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE
    assert "keyk_tail_addon_boost_base_cash_lowbase_robustness/downside_concentration.csv" in module.DEFAULT_DOWNSIDE
    assert "keyk_tail_addon_boost_base_cash_cond_guard_robustness/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE
    assert "keyk_tail_addon_boost_base_cash_cond_guard_robustness/downside_concentration.csv" in module.DEFAULT_DOWNSIDE
    assert "keyk_tail_addon_boost_base_cash_cond_guard_robustness_12m/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE
    assert "keyk_tail_addon_boost_base_cash_cond_guard_robustness_12m/downside_concentration.csv" in module.DEFAULT_DOWNSIDE


def test_loss_audit_parses_base_cash_variant() -> None:
    module = _load_module("analyze_keyk_tail_addon_boost_loss_windows.py")

    spec = module._variant_spec("cashbase_d10_g3_zz500_ret60_ge0_tail10_add8_boost5_base55")

    assert spec["addon_rule"] == "d10_g3"
    assert spec["regime_rule"] == "zz500_ret60_ge0"
    assert spec["base_weight"] == 0.55
    assert abs(spec["cash_weight"] - 0.22) < 1e-12


def test_loss_audit_base_cash_component_uses_base_weight() -> None:
    module = _load_module("analyze_keyk_tail_addon_boost_loss_windows.py")
    row = {"variant": "case", "window": "w", "start": "s", "end": "e", "total_return": -0.01, "max_drawdown": 0.02}
    series = {
        "base": np.array([0.98]),
        "tail": np.array([1.10]),
        "addon": np.array([0.80]),
        "boost": np.array([1.20]),
    }
    spec = {"base_weight": 0.55, "tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05, "cash_weight": 0.22}

    component = module._component_row(row, series, spec)

    assert abs(component["base_weight"] - 0.55) < 1e-12
    assert abs(component["cash_weight"] - 0.22) < 1e-12
    assert abs(component["base_weighted_contribution"] - -0.011) < 1e-12
