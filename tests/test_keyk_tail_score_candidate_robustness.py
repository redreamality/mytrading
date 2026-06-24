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


def _row(variant: str, avg_return: float) -> dict[str, float | str]:
    return {
        "scope": "exclude_2021",
        "variant": variant,
        "window_profit_factor": 2.0 + avg_return,
        "payoff_ratio": 1.0,
        "avg_return": avg_return,
        "worst_return": -0.01,
        "worst_drawdown": 0.02,
    }


def test_delta_vs_scorebin_base_variant() -> None:
    module = _load_module("analyze_keyk_tail_score_candidate_robustness.py")
    rows = [
        _row("scorebin_base_w0", 0.01),
        _row("scorebin_le24_time60_else_time120_w10", 0.03),
    ]

    deltas = module._delta_vs_base(rows, "scorebin_base_w0")

    assert len(deltas) == 1
    assert deltas[0]["variant"] == "scorebin_le24_time60_else_time120_w10"
    assert abs(deltas[0]["avg_return_delta"] - 0.02) < 1e-12


def test_audit_reads_multiple_optional_csvs(tmp_path: Path) -> None:
    module = _load_module("audit_keyk_tail_profile_promotion.py")
    old = tmp_path / "old.csv"
    new = tmp_path / "new.csv"
    pd.DataFrame([{"variant": "old", "window_profit_factor": 2.4}]).to_csv(old, index=False)
    pd.DataFrame([{"variant": "scorebin", "window_profit_factor": 3.2}]).to_csv(new, index=False)

    frame = module._optional_csvs(f"{old},{tmp_path / 'missing.csv'},{new}")

    assert set(frame["variant"]) == {"old", "scorebin"}
