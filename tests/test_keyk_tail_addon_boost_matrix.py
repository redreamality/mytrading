from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def _load_module():
    path = Path("scripts/research/blend_keyk_tail_addon_boost_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_blend_combo_combines_base_tail_addon_and_boost() -> None:
    module = _load_module()
    base = [
        {"point": "start", "equity": 1.0},
        {"point": "daily", "equity": 1.1},
    ]

    series = module._blend_combo(
        base,
        np.array([1.2]),
        np.array([1.4]),
        np.array([1.5]),
        0.10,
        0.05,
        0.08,
    )

    assert abs(float(series[0]) - 1.157) < 1e-12


def test_variant_names_include_addon_and_boost_weights() -> None:
    module = _load_module()

    variant = module._variant("d10_g3", "zz500_ret60_ge0", 0.10, 0.05, 0.08)

    assert variant == "addboost_d10_g3_zz500_ret60_ge0_tail10_add5_boost8"


def test_scoreboard_includes_addon_boost_source() -> None:
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    assert any(name == "addon_boost" for name, _path in module.SOURCES)


def test_profile_export_parses_addon_boost_params() -> None:
    path = Path("scripts/research/export_keyk_tail_candidate_profiles.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    params = module._parameters("addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost5")

    assert params["observe_days"] == 10
    assert params["min_follow_gain"] == 0.03
    assert params["regime_rule"] == "zz500_ret60_ge0"
    assert params["tail_weight"] == 0.10
    assert params["addon_weight"] == 0.08
    assert params["boost_weight"] == 0.05


def test_promotion_audit_defaults_include_addon_boost_robustness() -> None:
    path = Path("scripts/research/audit_keyk_tail_profile_promotion.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    assert "keyk_tail_addon_boost_candidate_robustness/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE
    assert "keyk_tail_addon_boost_candidate_robustness/downside_concentration.csv" in module.DEFAULT_DOWNSIDE
    assert "keyk_tail_addon_boost_candidate_robustness_12m/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE


def test_promotion_audit_uses_worst_downside_share_across_validations() -> None:
    path = Path("scripts/research/audit_keyk_tail_profile_promotion.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    downside = pd.DataFrame({
        "variant": ["case", "case"],
        "worst_n_loss_share": [0.42, 1.0],
    })

    assert module._loss_share("case", downside) == 1.0


def test_loss_audit_parses_addboost_variant() -> None:
    path = Path("scripts/research/analyze_keyk_tail_addon_boost_loss_windows.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    parsed = module._variant_spec("addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost5")

    assert parsed["addon_rule"] == "d10_g3"
    assert parsed["regime_rule"] == "zz500_ret60_ge0"
    assert parsed["tail_weight"] == 0.10
    assert parsed["addon_weight"] == 0.08
    assert parsed["boost_weight"] == 0.05


def test_loss_audit_component_row_uses_weighted_contributions() -> None:
    path = Path("scripts/research/analyze_keyk_tail_addon_boost_loss_windows.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    row = {"variant": "case", "window": "w", "start": "s", "end": "e", "total_return": -0.01, "max_drawdown": 0.02}
    series = {
        "base": np.array([0.98]),
        "tail": np.array([1.10]),
        "addon": np.array([0.80]),
        "boost": np.array([1.20]),
    }
    spec_data = {"tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05}

    component = module._component_row(row, series, spec_data)

    assert abs(component["addon_weighted_contribution"] - -0.016) < 1e-12
    assert component["worst_sleeve"] == "addon"


def test_base_weak_audit_splits_key_and_big_contributions() -> None:
    path = Path("scripts/research/analyze_keyk_base_weak_windows.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    loss = pd.Series({
        "window": "w", "start": "s", "end": "e",
        "total_return": -0.02, "max_drawdown": 0.03,
        "base_return": -0.01, "base_weighted_contribution": -0.0077,
        "tail_weighted_contribution": 0.001,
        "addon_weighted_contribution": 0.002,
        "boost_weighted_contribution": 0.003,
    })
    key = {"total_return": -0.02, "profit_factor": 0.5, "max_drawdown": 0.04, "total_trades": 2, "avg_return_per_trade": -0.01}
    big = {"total_return": 0.01, "profit_factor": 2.0, "max_drawdown": 0.02, "total_trades": 3, "avg_return_per_trade": 0.01}

    row = module._row(loss, {"total_return": -0.01}, key, big, 0.30)

    assert abs(row["key_weighted_contribution"] - -0.01078) < 1e-12
    assert abs(row["big_weighted_contribution"] - 0.00231) < 1e-12
    assert row["base_drag_leg"] == "key"


def test_base_cash_matrix_blends_cash_weight() -> None:
    path = Path("scripts/research/blend_keyk_tail_addon_boost_base_cash_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    base = [{"point": "daily", "equity": 1.1}]
    spec_data = {"tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05}

    series = module._blend_cash(base, np.array([1.2]), np.array([1.3]), np.array([1.4]), spec_data, 0.70)

    assert abs(float(series[0]) - 1.134) < 1e-12
    assert abs(module._cash_weight(0.70, spec_data) - 0.07) < 1e-12


def test_base_cash_matrix_rejects_overallocated_weights() -> None:
    path = Path("scripts/research/blend_keyk_tail_addon_boost_base_cash_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    try:
        module._cash_weight(0.90, {"tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05})
    except ValueError:
        return

    raise AssertionError("expected overallocated weights to fail")


def test_base_cash_matrix_guard_variant_names() -> None:
    path = Path("scripts/research/blend_keyk_tail_addon_boost_base_cash_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    spec_data = {"addon_rule": "d10_g3", "regime_rule": "zz500_ret60_ge0", "tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05}

    assert module._variant(spec_data, 0.25) == "cashbase_d10_g3_zz500_ret60_ge0_tail10_add8_boost5_base25"
    assert module._variant(spec_data, 0.25, "low_heat").startswith("cashbaseguard_low_heat_")


def test_base_cash_matrix_reads_selected_guard_specs() -> None:
    path = Path("scripts/research/blend_keyk_tail_addon_boost_base_cash_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    specs = module._guard_specs("all,score_lte28")

    assert [name for name, _rules in specs] == ["all", "score_lte28"]
    assert specs[1][1]["score"] == ("<=", 28.0)


def test_conditional_amount_guard_passes_only_after_zz500_threshold() -> None:
    path = Path("scripts/research/keyk_tail_amount_guard_rules.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    guard = "amount_lte33_if_zz500_ret60_ge5"

    assert module.guard_specs(guard)[0][0] == guard
    assert module.passes({"sh000905_ret60": 0.049, "amount_billion": 99.0}, guard, {})
    assert module.passes({"sh000905_ret60": 0.05, "amount_billion": 3.3}, guard, {})
    assert not module.passes({"sh000905_ret60": 0.05, "amount_billion": 3.31}, guard, {})


def test_duplicate_exposure_guard_matches_addon_to_source_tail_event() -> None:
    path = Path("scripts/research/blend_keyk_tail_duplicate_exposure_guard_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    addon = {"code": "300001", "buy_date": "2021-01-15", "source_buy_date": "2021-01-05"}
    boost = {"code": "300001", "buy_date": "2021-01-05"}

    assert module._event_key(addon) == module._event_key(boost)


def test_duplicate_exposure_guard_filters_only_overlapping_overlay() -> None:
    path = Path("scripts/research/blend_keyk_tail_duplicate_exposure_guard_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    addons = [
        {"code": "300001", "buy_date": "2021-01-15", "source_buy_date": "2021-01-05"},
        {"code": "300002", "buy_date": "2021-01-20", "source_buy_date": "2021-01-10"},
    ]
    boosts = [
        {"code": "300001", "buy_date": "2021-01-05"},
        {"code": "300003", "buy_date": "2021-01-12"},
    ]

    no_addon, same_boosts = module._apply_duplicate_rule("skip_addon_if_boosted", addons, boosts)
    same_addons, no_boost = module._apply_duplicate_rule("skip_boost_if_addon", addons, boosts)
    no_addon2, no_boost2 = module._apply_duplicate_rule("skip_overlap_overlays", addons, boosts)

    assert [row["code"] for row in no_addon] == ["300002"]
    assert [row["code"] for row in same_boosts] == ["300001", "300003"]
    assert [row["code"] for row in same_addons] == ["300001", "300002"]
    assert [row["code"] for row in no_boost] == ["300003"]
    assert [row["code"] for row in no_addon2] == ["300002"]
    assert [row["code"] for row in no_boost2] == ["300003"]
