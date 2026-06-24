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


def test_scoreboard_sources_include_score_bin_exit() -> None:
    module = _load_module("summarize_keyk_tail_candidate_scoreboard.py")

    assert any(name == "score_bin_exit" for name, _path in module.SOURCES)


def test_scoreboard_sources_include_stop_expanded_audit() -> None:
    module = _load_module("summarize_keyk_tail_candidate_scoreboard.py")

    assert any(name == "score_bin_stop_expanded" for name, _path in module.SOURCES)


def test_scoreboard_rejects_stop_expanded_rules() -> None:
    module = _load_module("summarize_keyk_tail_candidate_scoreboard.py")

    profile = module._decision_profile({
        "source": "score_bin_stop_expanded",
        "variant": "scorebin_le24_stop5_time60_else_time120_w10",
        "clean_pf": 3.5,
        "all_pf": 4.5,
        "stress_pf": 3.8,
        "clean_dd": 0.03,
        "all_dd": 0.03,
    })

    assert profile == ("reject_or_overfit", 3)


def test_profile_export_parses_score_bin_rule() -> None:
    module = _load_module("export_keyk_tail_candidate_profiles.py")

    params = module._parameters("scorebin_le24_time60_else_time120_w15")

    assert params["score_lte"] == 32.0
    assert params["conditional_exit_rule"] == "le24_time60_else_time120"
    assert params["tail_weight"] == 0.15


def test_profile_export_selects_rejected_stop_take_profit() -> None:
    module = _load_module("export_keyk_tail_candidate_profiles.py")
    board = pd.DataFrame([
        {"source": "score_bin_stop_expanded", "decision_profile": "reject_or_overfit", "variant": "scorebin_le24_stop5_time60_else_time120_w10", "clean_pf": 2.7, "all_pf": 3.6, "year2021_pf": 0.6},
        {"source": "score_bin_stop_expanded", "decision_profile": "reject_or_overfit", "variant": "scorebin_le24_stop5_time60_else_time120_w15", "clean_pf": 2.9, "all_pf": 3.9, "year2021_pf": 0.7},
    ])

    selected = module._select_profile(board, "rejected_stop_take_profit")
    gate = module._gate("rejected_stop_take_profit", selected)

    assert selected["variant"].endswith("_w15")
    assert gate["status"] == "reject"
    assert all(gate["checks"].values())
