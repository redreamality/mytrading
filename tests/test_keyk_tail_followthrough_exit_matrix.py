from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd


def _load_module():
    path = Path("scripts/research/blend_keyk_tail_followthrough_exit_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _prices(highs: list[float], closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame({
        "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]).date,
        "high": highs,
        "close": closes,
    })


def _trade() -> dict:
    return {
        "code": "000001",
        "buy_date": "2024-01-02",
        "sell_date": "2024-03-01",
        "buy_price": 10.0,
        "sell_price": 11.0,
        "return": 0.10,
        "holding_days": 60,
    }


def test_followthrough_exits_when_early_gain_is_too_small() -> None:
    module = _load_module()

    out = module._followthrough_trade(_trade(), _prices([10.0, 10.2, 10.3, 10.4], [10.0, 9.8, 9.7, 9.6]), 2, 0.05)

    assert out["sell_date"] == "2024-01-04"
    assert out["holding_days"] == 2
    assert out["exit_reason"] == "weak_followthrough"
    assert round(out["return"], 6) == -0.03


def test_followthrough_keeps_original_trade_after_enough_gain() -> None:
    module = _load_module()
    trade = _trade()

    out = module._followthrough_trade(trade, _prices([10.0, 10.6, 10.3, 10.4], [10.0, 10.5, 10.2, 10.1]), 2, 0.05)

    assert out == trade


def test_followthrough_audit_compares_same_weight_reference() -> None:
    module = _load_module()
    scoped = [
        {"scope": "clean_pre_2025", "variant": "ft_ref_w10", "window_profit_factor": 3.0, "payoff_ratio": 2.0, "avg_return": 0.01, "worst_drawdown": 0.03},
        {"scope": "clean_pre_2025", "variant": "ft_d10_g5_w10", "window_profit_factor": 3.4, "payoff_ratio": 2.1, "avg_return": 0.012, "worst_drawdown": 0.028},
    ]

    audit = module._audit_rows(scoped)

    assert abs(audit[0]["pf_delta_vs_ref"] - 0.4) < 1e-12
    assert abs(audit[0]["avg_return_delta_vs_ref"] - 0.002) < 1e-12


def test_scoreboard_includes_and_rejects_followthrough_source() -> None:
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    profile = module._decision_profile({
        "source": "followthrough_exit",
        "variant": "ft_d10_g3_w5",
        "clean_pf": 4.0,
        "all_pf": 5.0,
        "stress_pf": 4.0,
        "clean_dd": 0.03,
        "all_dd": 0.03,
    })

    assert any(name == "followthrough_exit" for name, _path in module.SOURCES)
    assert profile == ("reject_or_overfit", 3)


def test_profile_export_selects_rejected_followthrough() -> None:
    path = Path("scripts/research/export_keyk_tail_candidate_profiles.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    board = pd.DataFrame([
        {"source": "followthrough_exit", "decision_profile": "reject_or_overfit", "variant": "ft_d10_g3_w5", "clean_pf": 1.95, "all_pf": 2.59, "year2021_pf": 0.58},
        {"source": "followthrough_exit", "decision_profile": "reject_or_overfit", "variant": "ft_d5_g3_w5", "clean_pf": 1.81, "all_pf": 2.45, "year2021_pf": 0.43},
    ])

    selected = module._select_profile(board, "rejected_followthrough")
    params = module._parameters(selected["variant"])
    gate = module._gate("rejected_followthrough", selected)

    assert selected["variant"] == "ft_d10_g3_w5"
    assert params["observe_days"] == 10
    assert params["min_follow_gain"] == 0.03
    assert gate["status"] == "reject"
