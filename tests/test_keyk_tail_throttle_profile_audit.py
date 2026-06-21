from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd


def _load_module(filename: str):
    path = Path("scripts/research").joinpath(filename).resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_scoreboard_sources_include_regime_throttle() -> None:
    module = _load_module("summarize_keyk_tail_candidate_scoreboard.py")

    assert any(name == "regime_throttle" for name, _path in module.SOURCES)


def test_profile_export_selects_and_parses_rejected_throttle() -> None:
    module = _load_module("export_keyk_tail_candidate_profiles.py")
    board = pd.DataFrame([
        {"source": "regime_throttle", "decision_profile": "reject_or_overfit", "variant": "low", "clean_pf": 2.6, "all_pf": 3.2, "year2021_pf": 0.9},
        {"source": "regime_throttle", "decision_profile": "reject_or_overfit", "variant": "throttle_zz500_ret60_ge0_normal10_risk5", "clean_pf": 2.8, "all_pf": 3.8, "year2021_pf": 0.7},
    ])

    selected = module._select_profile(board, "rejected_throttle")
    params = module._parameters("throttle_zz500_ret60_ge0_normal10_risk5")
    gate = module._gate("rejected_throttle", selected)

    assert selected["variant"] == "throttle_zz500_ret60_ge0_normal10_risk5"
    assert params["regime_rule"] == "zz500_ret60_ge0"
    assert params["normal_weight"] == 0.10
    assert params["risk_weight"] == 0.05
    assert gate["status"] == "reject"
    assert all(gate["checks"].values())


def test_promotion_audit_rejects_throttle_profile() -> None:
    module = _load_module("audit_keyk_tail_profile_promotion.py")
    profile = {"profile": "rejected_throttle", "variant": "t", "gate": {"status": "reject"}}
    board = pd.DataFrame([{"variant": "t", "clean_pf": 2.8, "all_pf": 3.8, "stress_pf": 2.9, "clean_dd": 0.03, "year2021_pf": 0.7}])

    audit = module._audit_profile(profile, board, pd.DataFrame(), pd.DataFrame())

    assert audit["action"] == "reject_do_not_promote"
    assert audit["hard_blockers"] == ""


def test_promotion_audit_rejects_stop_take_profit_profile() -> None:
    module = _load_module("audit_keyk_tail_profile_promotion.py")
    profile = {"profile": "rejected_stop_take_profit", "variant": "s", "gate": {"status": "reject"}}
    board = pd.DataFrame([{"variant": "s", "clean_pf": 2.9, "all_pf": 3.9, "stress_pf": 2.1, "clean_dd": 0.04, "year2021_pf": 0.7}])

    audit = module._audit_profile(profile, board, pd.DataFrame(), pd.DataFrame())

    assert audit["action"] == "reject_do_not_promote"
    assert audit["next_validation"].startswith("keep as negative evidence")


def test_promotion_audit_keeps_exit_switch_diagnostic_only() -> None:
    module = _load_module("audit_keyk_tail_profile_promotion.py")
    profile = {"profile": "exit_switch_diagnostic", "variant": "x", "gate": {"status": "diagnostic_only"}}
    board = pd.DataFrame([{"variant": "x", "clean_pf": 4.4, "all_pf": 5.6, "stress_pf": 4.8, "clean_dd": 0.041, "year2021_pf": 1.1}])

    audit = module._audit_profile(profile, board, pd.DataFrame(), pd.DataFrame())

    assert audit["action"] == "keep_diagnostic_only"
    assert audit["hard_blockers"] == ""


def test_promotion_audit_rejects_followthrough_profile() -> None:
    module = _load_module("audit_keyk_tail_profile_promotion.py")
    profile = {"profile": "rejected_followthrough", "variant": "f", "gate": {"status": "reject"}}
    board = pd.DataFrame([{"variant": "f", "clean_pf": 1.9, "all_pf": 2.6, "stress_pf": 1.2, "clean_dd": 0.04, "year2021_pf": 0.6}])

    audit = module._audit_profile(profile, board, pd.DataFrame(), pd.DataFrame())

    assert audit["action"] == "reject_do_not_promote"
    assert "follow-through" in audit["next_validation"]
