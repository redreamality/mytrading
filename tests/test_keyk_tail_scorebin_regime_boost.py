from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np


def _load_module():
    path = Path("scripts/research/blend_keyk_tail_scorebin_regime_boost_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_blend_boost_adds_subset_sleeve_weight() -> None:
    module = _load_module()
    base = [
        {"point": "start", "equity": "1.00"},
        {"point": "end", "equity": "1.10"},
    ]

    series = module._blend_boost(base, np.array([1.30]), np.array([1.50]), 0.10, 0.05)

    assert abs(float(series[0]) - 1.14) < 1e-12


def test_variant_names_include_scorebin_and_regime_rules() -> None:
    module = _load_module()

    variant = module._variant("le24_time60_else_time120", "hs300_above_ma60", 0.10, 0.05)

    assert variant == "scorebinboost_le24_time60_else_time120_hs300_above_ma60_tail10_plus5"


def test_scoreboard_includes_scorebin_regime_boost_source() -> None:
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    assert any(name == "scorebin_regime_boost" for name, _path in module.SOURCES)


def test_profile_export_parses_scorebin_regime_boost_params() -> None:
    path = Path("scripts/research/export_keyk_tail_candidate_profiles.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    params = module._parameters("scorebinboost_le24_time60_else_time120_zz500_ret60_ge0_tail10_plus5")

    assert params["conditional_exit_rule"] == "le24_time60_else_time120"
    assert params["regime_rule"] == "zz500_ret60_ge0"
    assert params["tail_weight"] == 0.10
    assert params["boost_weight"] == 0.05
