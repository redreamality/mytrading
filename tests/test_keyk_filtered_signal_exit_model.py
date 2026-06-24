from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd


def _load_module():
    path = Path("scripts/research/keyk_filtered_signal_exit_model.py").resolve()
    spec = importlib.util.spec_from_file_location("keyk_filtered_signal_exit_model", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_filtered_signal_entries_excludes_reclaim2_kept_source_keys() -> None:
    module = _load_module()
    entries = pd.DataFrame([
        {"variant": "key_entry_signal", "code": "000001", "signal_date": "2024-01-02"},
        {"variant": "key_entry_signal", "code": "000002", "signal_date": "2024-01-03"},
        {"variant": "key_entry_reclaim2", "code": "000001", "signal_date": "2024-01-02"},
    ])

    filtered = module.filtered_signal_entries(entries)

    assert filtered["code"].tolist() == ["000002"]


def test_exit_specs_parse_stop_take_profit_and_trailing_parts() -> None:
    module = _load_module()
    spec = module.parse_specs("tp50_stop8_trail30dd12_time120")[0]

    assert spec.max_days == 120
    assert spec.stop_loss == 0.08
    assert spec.take_profit == 0.50
    assert spec.trail_activate == 0.30
    assert spec.trail_drawdown == 0.12


def test_simulate_trade_uses_conservative_stop_before_take_profit() -> None:
    module = _load_module()
    frame = pd.DataFrame({
        "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]),
        "open": [10.0, 10.0, 10.0],
        "high": [13.0, 10.0, 10.0],
        "low": [9.4, 10.0, 10.0],
        "close": [12.0, 10.0, 10.0],
    })
    spec = module.ExitSpec("tp20_stop5_time3", max_days=3, stop_loss=0.05, take_profit=0.20)

    trade = module.simulate_trade(frame, 0, spec)

    assert trade["reason_key"] == "stop_loss"
    assert round(trade["return"], 6) == -0.05


def test_trailing_stop_uses_prior_high_watermark() -> None:
    module = _load_module()
    frame = pd.DataFrame({
        "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]),
        "open": [10.0, 10.0, 10.0],
        "high": [10.5, 12.1, 11.0],
        "low": [9.8, 10.0, 10.5],
        "close": [10.2, 11.5, 10.8],
    })
    spec = module.ExitSpec("trail20dd10_time3", max_days=3, trail_activate=0.20, trail_drawdown=0.10)

    trade = module.simulate_trade(frame, 0, spec)

    assert trade["reason_key"] == "trailing_stop"
    assert trade["sell_date"] == "2024-01-04"
    assert round(trade["return"], 6) == 0.089


def test_scoped_summary_keeps_pre_and_post_2025_samples_separate() -> None:
    module = _load_module()
    rows = [
        {"variant": "time120", "return": 0.2, "holding_days": 120, "buy_year": 2024},
        {"variant": "time120", "return": -0.1, "holding_days": 120, "buy_year": 2025},
    ]

    summary = module.scoped_summary_rows(rows)

    pre = [r for r in summary if r["scope"] == "pre_2025_2020_2024"][0]
    post = [r for r in summary if r["scope"] == "post_2024_2025_2026"][0]
    assert pre["profit_factor"] == 999.0
    assert post["profit_factor"] == 0.0
