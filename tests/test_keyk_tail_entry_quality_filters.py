from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest


def _load_module():
    path = Path("scripts/research/analyze_keyk_tail_entry_quality_filters.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("analyze_keyk_tail_entry_quality_filters", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_passes_requires_all_observed_thresholds() -> None:
    module = _load_module()

    assert module._passes({"score": 24, "entry_gap": 0.02}, {"score": ("<=", 28), "entry_gap": ("<=", 0.03)})
    assert not module._passes({"score": 30, "entry_gap": 0.02}, {"score": ("<=", 28), "entry_gap": ("<=", 0.03)})
    assert not module._passes({"score": 24}, {"score": ("<=", 28), "entry_gap": ("<=", 0.03)})


def test_summary_row_keeps_right_tail_and_failure_metrics() -> None:
    module = _load_module()
    gains = pd.Series([-0.02, 0.05, 0.30, 0.80])

    row = module._summary_row("case", {}, 120, 8, gains)

    assert row["n"] == 4
    assert row["kept_share"] == 0.5
    assert row["hit_30pct"] == 0.5
    assert row["hit_50pct"] == 0.25
    assert row["no_gain_rate"] == 0.25
    assert row["mean_max_gain"] == pytest.approx(0.2825)


def test_delta_vs_all_compares_same_horizon() -> None:
    module = _load_module()
    summary = pd.DataFrame([
        {"rule": "all", "horizon_days": 120, "hit_50pct": 0.20, "no_gain_rate": 0.10, "mean_max_gain": 0.30},
        {"rule": "case", "horizon_days": 120, "hit_50pct": 0.30, "no_gain_rate": 0.08, "mean_max_gain": 0.40},
    ])

    delta = module._delta_vs_all(summary).iloc[0]

    assert delta["delta_hit_50pct"] == pytest.approx(0.10)
    assert delta["delta_no_gain_rate"] == pytest.approx(-0.02)
    assert delta["delta_mean_max_gain"] == pytest.approx(0.10)
