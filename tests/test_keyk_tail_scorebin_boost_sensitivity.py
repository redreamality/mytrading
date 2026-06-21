from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd


def _load_module():
    path = Path("scripts/research/summarize_keyk_tail_scorebin_boost_sensitivity.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_params_parse_long_scorebin_and_regime_rules() -> None:
    module = _load_module()

    params = module._params("scorebinboost_le24_time60_else_time120_zz500_ret60_ge0_tail10_plus8")

    assert params["scorebin_rule"] == "le24_time60_else_time120"
    assert params["regime_rule"] == "zz500_ret60_ge0"
    assert params["tail_weight"] == 0.10
    assert params["boost_weight"] == 0.08


def test_decision_distinguishes_drawdown_breach_from_plateau() -> None:
    module = _load_module()
    clean = {"window_profit_factor": 4.6}
    all_ok = {"window_profit_factor": 5.4, "worst_drawdown": 0.049}
    all_too_deep = {"window_profit_factor": 5.5, "worst_drawdown": 0.051}
    stress = {"window_profit_factor": 5.0}
    y2021 = {"window_profit_factor": 1.4}

    assert module._decision(clean, all_ok, stress, y2021, 3.5, 0.52)[0] == "offensive_plateau"
    assert module._decision(clean, all_too_deep, stress, y2021, 3.5, 0.52)[0] == "diagnostic_high_return"


def test_decision_requires_robustness_evidence_for_plateau() -> None:
    module = _load_module()
    clean = {"window_profit_factor": 4.6}
    all_scope = {"window_profit_factor": 5.4, "worst_drawdown": 0.049}
    stress = {"window_profit_factor": 5.0}
    y2021 = {"window_profit_factor": 1.4}

    assert module._decision(clean, all_scope, stress, y2021, pd.NA, pd.NA)[0] == "needs_robustness"


def test_write_readme_handles_empty_plateau(tmp_path: Path) -> None:
    module = _load_module()
    frame = pd.DataFrame([
        {
            "decision": "diagnostic_high_return",
            "variant": module.DEFAULT_VARIANT,
            "clean_pf": 5.0,
            "all_pf": 6.0,
            "stress_pf": 7.0,
            "year2021_pf": 2.0,
            "clean_payoff": 2.0,
            "all_dd": 0.051,
            "worst_leave_one_pf": 4.0,
            "worst_n_loss_share": 1.0,
            "regime_rule": "zz500_ret60_ge0",
            "boost_weight": 0.08,
        }
    ])

    path = tmp_path / "README.md"
    module._write_readme(path, frame)

    assert "No variant clears" in path.read_text(encoding="utf-8")
