from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


def _load_module():
    path = Path("scripts/research/blend_keyk_tail_quality_boost_base_cash_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_quality_boost_base_cash_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_scoreboard_module():
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location("summarize_keyk_tail_candidate_scoreboard", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_research_module(filename: str):
    path = Path("scripts/research").joinpath(filename).resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_quality_trades_can_select_tail_addon_or_both() -> None:
    module = _load_module()
    rules = {"raw_count": (">=", 2.0)}
    tail = [{"code": "a", "raw_count": 2}, {"code": "b", "raw_count": 1}]
    addons = [{"code": "c", "raw_count": 3}, {"code": "d", "raw_count": 1}]

    assert [row["code"] for row in module._quality_trades("tail", tail, addons, rules)] == ["a"]
    assert [row["code"] for row in module._quality_trades("addon", tail, addons, rules)] == ["c"]
    assert [row["code"] for row in module._quality_trades("both", tail, addons, rules)] == ["a", "c"]


def test_blend_allocates_quality_weight_from_cash() -> None:
    module = _load_module()
    base = [{"point": "daily", "equity": 1.1}]
    spec = {"tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05}

    series = module._blend(base, np.array([1.2]), np.array([1.3]), np.array([1.4]), np.array([1.5]), spec, 0.25, 0.02)

    assert float(series[0]) == pytest.approx(1.099)


def test_blend_rejects_overallocated_quality_weight() -> None:
    module = _load_module()
    base = [{"point": "daily", "equity": 1.0}]
    spec = {"tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05}

    with pytest.raises(ValueError):
        module._blend(base, np.array([1.0]), np.array([1.0]), np.array([1.0]), np.array([1.0]), spec, 0.80, 0.10)


def test_scoreboard_includes_quality_boost_observation_source() -> None:
    module = _load_scoreboard_module()

    assert any(name == "quality_boost" for name, _path in module.SOURCES)
    assert "qboost_raw_gte2_addon_q2_base25" in module.NAMED_VARIANTS


def test_scoreboard_marks_quality_boost_as_risk_smoothing() -> None:
    module = _load_scoreboard_module()

    profile = module._decision_profile({
        "source": "quality_boost",
        "variant": "qboost_raw_gte2_addon_q2_base25",
        "clean_pf": 13.6,
        "all_pf": 15.4,
        "stress_pf": 8.5,
        "clean_dd": 0.039,
        "all_dd": 0.039,
    })

    assert profile == ("risk_smoothing_candidate", 1)


def test_profile_export_parses_quality_boost_params_and_prefers_q2() -> None:
    module = _load_research_module("export_keyk_tail_candidate_profiles.py")
    params = module._parameters("qboost_raw_gte2_addon_q2_base25")
    board = pd.DataFrame([
        {"decision_profile": "risk_smoothing_candidate", "variant": "qboost_score_lte28_tail_q5_base25", "clean_pf": 14.3, "stress_pf": 9.0, "clean_dd": 0.047},
        {"decision_profile": "risk_smoothing_candidate", "variant": "qboost_raw_gte2_addon_q2_base25", "clean_pf": 13.6, "stress_pf": 8.5, "clean_dd": 0.039},
    ])

    selected = module._select_profile(board, "risk_smoothing_candidate")

    assert params["quality_rule"] == "raw_gte2"
    assert params["quality_source"] == "addon"
    assert params["quality_weight"] == pytest.approx(0.02)
    assert params["base_weight"] == pytest.approx(0.25)
    assert selected["variant"] == "qboost_raw_gte2_addon_q2_base25"


def test_promotion_audit_observes_quality_boost_candidate() -> None:
    module = _load_research_module("audit_keyk_tail_profile_promotion.py")
    profile = {"profile": "risk_smoothing_candidate", "variant": "qboost_raw_gte2_addon_q2_base25", "gate": {"status": "watch"}}
    row = {"clean_pf": 13.6, "stress_pf": 8.5, "clean_dd": 0.039, "year2021_pf": 9.9}
    leave_one = pd.DataFrame([{"variant": "qboost_raw_gte2_addon_q2_base25", "window_profit_factor": 12.5}])
    downside = pd.DataFrame([{"variant": "qboost_raw_gte2_addon_q2_base25", "worst_n_loss_share": 0.65}])

    checks = module._checks(profile, row, leave_one, downside)

    assert checks["gate_pass"]
    assert module._action("risk_smoothing_candidate", []) == "observe_risk_smoothing_candidate"
    assert "keyk_tail_quality_boost_weight_sensitivity_robustness/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE


def test_quality_boost_loss_audit_parses_qboost_spec() -> None:
    module = _load_research_module("analyze_keyk_tail_quality_boost_loss_windows.py")

    spec = module._qboost_spec("qboost_raw_gte2_addon_q2_base25")

    assert spec == {
        "quality_rule": "raw_gte2",
        "quality_source": "addon",
        "quality_weight": 0.02,
        "base_weight": 0.25,
    }


def test_quality_boost_loss_audit_component_row_includes_quality_weight() -> None:
    module = _load_research_module("analyze_keyk_tail_quality_boost_loss_windows.py")
    row = {"variant": "qboost_raw_gte2_addon_q2_base25", "window": "202101_202106", "start": "2021-01-01", "end": "2021-06-30", "total_return": -0.02, "max_drawdown": 0.04}
    series = {
        "base": np.array([0.98]),
        "tail": np.array([1.10]),
        "addon": np.array([0.90]),
        "boost": np.array([1.00]),
        "quality": np.array([1.50]),
    }
    spec = {"tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05}
    qspec = {"base_weight": 0.25, "quality_weight": 0.02}

    component = module._component_row(row, series, spec, qspec)

    assert component["cash_weight"] == pytest.approx(0.50)
    assert component["quality_weighted_contribution"] == pytest.approx(0.01)
    assert component["addon_weighted_contribution"] == pytest.approx(-0.008)
    assert component["worst_sleeve"] == "addon"
    assert component["positive_sleeves"] == 2


def test_quality_boost_loss_audit_trade_rows_use_quality_sleeve_weight() -> None:
    module = _load_research_module("analyze_keyk_tail_quality_boost_loss_windows.py")
    trades = [{
        "code": "300001",
        "buy_signal_date": "2021-01-04",
        "buy_date": "2021-01-05",
        "sell_date": "2021-02-01",
        "return": -0.12,
        "score": 21.0,
        "raw_count": 2.0,
        "source_buy_date": "2021-01-05",
    }]
    spec = {"tail_weight": 0.10, "addon_weight": 0.08, "boost_weight": 0.05}
    qspec = {"quality_weight": 0.02}

    rows = module._trade_rows("202101_202106", "2021-01-01", "2021-06-30", "quality", trades, spec, qspec)

    assert rows[0]["weighted_return"] == pytest.approx(-0.0024)
    assert rows[0]["raw_count"] == 2.0
