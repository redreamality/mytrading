from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd


def _load_module():
    path = Path("scripts/research/blend_keyk_tail_exit_regime_switch_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_profile_module():
    path = Path("scripts/research/export_keyk_tail_candidate_profiles.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_selected_switches_exit_only_when_regime_passes() -> None:
    module = _load_module()
    grouped = {
        ("000001", "2024-01-01"): {
            "time60": {"variant": "time60", "score": 22.0, "sh000905_ret60_ge0": True},
            "tp50_stop8_time120": {"variant": "tp50_stop8_time120", "score": 22.0},
        },
        ("000002", "2024-01-02"): {
            "time60": {"variant": "time60", "score": 22.0, "sh000905_ret60_ge0": False},
            "tp50_stop8_time120": {"variant": "tp50_stop8_time120", "score": 22.0},
        },
    }

    selected = module._selected(grouped, "le24_time60_else_time120", ("sh000905_ret60_ge0",), "tp50_stop8_time120")

    assert [row["variant"] for row in selected] == ["tp50_stop8_time120", "time60"]


def test_variant_name_is_compact_and_weighted() -> None:
    module = _load_module()

    name = module._variant("le24_time60_else_time120__zz500_ret60_ge0__tp50_stop8_time120", 0.10)

    assert name == "exitswitch_le24t60__zz500_ret60_ge0__tp50s8_w10"


def test_scoreboard_sources_include_exit_regime_switch_audit() -> None:
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    assert any(name == "exit_regime_switch" for name, _path in module.SOURCES)


def test_scoreboard_keeps_exit_switch_as_diagnostic() -> None:
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    profile = module._decision_profile({
        "source": "exit_regime_switch",
        "variant": "exitswitch_le24t60__hs300_above_ma60__time120_w15",
        "clean_pf": 4.4,
        "all_pf": 5.6,
        "stress_pf": 4.8,
        "clean_dd": 0.04,
        "all_dd": 0.04,
    })

    assert profile == ("regime_diagnostic", 2)


def test_scoreboard_excludes_exit_switch_reference_from_candidates() -> None:
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    scoped = pd.DataFrame([
        {"source": "exit_regime_switch", "scope": "clean_pre_2025", "variant": "exitswitch_ref_le24t60_w15", "window_profit_factor": 9.0},
        {"source": "exit_regime_switch", "scope": "clean_pre_2025", "variant": "exitswitch_le24t60__hs300_above_ma60__time120_w15", "window_profit_factor": 4.0},
    ])

    variants = module._candidate_variants(scoped, 8)

    assert "exitswitch_ref_le24t60_w15" not in variants
    assert "exitswitch_le24t60__hs300_above_ma60__time120_w15" in variants


def test_profile_export_selects_exit_switch_diagnostic() -> None:
    module = _load_profile_module()
    board = pd.DataFrame([
        {"source": "exit_regime_switch", "decision_profile": "regime_diagnostic", "variant": "exitswitch_le24t60__hs300_ret60_ge0__time120_w15", "clean_pf": 3.8, "all_pf": 5.0, "stress_pf": 4.7},
        {"source": "exit_regime_switch", "decision_profile": "regime_diagnostic", "variant": "exitswitch_le24t60__hs300_above_ma60__time120_w15", "clean_pf": 4.4, "all_pf": 5.6, "stress_pf": 4.8},
    ])

    selected = module._select_profile(board, "exit_switch_diagnostic")
    params = module._parameters(selected["variant"])

    assert selected["variant"] == "exitswitch_le24t60__hs300_above_ma60__time120_w15"
    assert params["regime_rule"] == "hs300_above_ma60"
    assert params["switch_exit_rule"] == "time120"
