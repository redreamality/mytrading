from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd


def _load_module():
    path = Path("scripts/research/audit_keyk_tail_profile_promotion.py").resolve()
    spec = importlib.util.spec_from_file_location("audit_keyk_tail_profile_promotion", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_missing_robustness_tables_are_reported_as_missing_evidence() -> None:
    module = _load_module()
    profile = {"profile": "regime_diagnostic", "variant": "boost", "gate": {"status": "diagnostic_only"}}
    row = {"clean_pf": 3.1, "stress_pf": 2.1, "clean_dd": 0.05, "year2021_pf": 1.1}

    checks = module._checks(profile, row, pd.DataFrame(), pd.DataFrame())

    assert not checks["missing_leave_one_evidence"]
    assert checks["leave_one_pf_floor"]
    assert not checks["missing_downside_evidence"]
    assert checks["loss_not_overconcentrated"]


def test_downside_concentration_prefers_primary_6m_evidence() -> None:
    module = _load_module()
    downside = pd.DataFrame(
        [
            {"variant": "case", "worst_n_loss_share": 0.60, "evidence_window": "6m"},
            {"variant": "case", "worst_n_loss_share": 1.00, "evidence_window": "12m"},
        ]
    )

    assert module._loss_share("case", downside) == 0.60
