from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def _load_module():
    path = Path("scripts/research/blend_keyk_tail_regime_throttle_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_regime_throttle_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_drawdown_module():
    path = Path("scripts/research/blend_keyk_tail_drawdown_throttle_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_drawdown_throttle_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_split_trades_separates_normal_and_risk_states() -> None:
    module = _load_module()
    trades = [
        {"code": "000001", "sh000300_ret60_ge0": True},
        {"code": "000002", "sh000300_ret60_ge0": False},
    ]

    normal, risk = module._split_trades(trades, ("sh000300_ret60_ge0",))

    assert [row["code"] for row in normal] == ["000001"]
    assert [row["code"] for row in risk] == ["000002"]


def test_blend_throttle_combines_base_normal_and_risk_weights() -> None:
    module = _load_module()
    base = [
        {"date": "2024-01-02", "point": "daily", "equity": 1.0},
        {"date": "2024-01-03", "point": "daily", "equity": 1.1},
    ]

    points, series = module._blend_throttle(
        base,
        pd.Series([1.2, 1.3]).to_numpy(),
        pd.Series([0.9, 1.0]).to_numpy(),
        0.10,
        0.05,
    )

    assert [point["date"] for point in points] == ["2024-01-02", "2024-01-03"]
    assert series.round(6).tolist() == [1.015, 1.115]


def test_throttle_variant_records_rule_and_weights() -> None:
    module = _load_module()

    assert module._variant("hs300_ret60_ge0", 0.10, 0.05) == "throttle_hs300_ret60_ge0_normal10_risk5"


def test_drawdown_throttle_daily_returns_start_from_one() -> None:
    module = _load_drawdown_module()

    returns = module._daily_returns(np.array([1.1, 1.21, 1.089]))

    assert returns.round(6).tolist() == [0.1, 0.1, -0.1]


def test_drawdown_throttle_uses_previous_drawdown_to_reduce_overlay() -> None:
    module = _load_drawdown_module()
    components = {
        "base": np.array([1.0, 1.0, 1.0]),
        "tail": np.array([0.9, 0.81, 1.62]),
        "addon": np.array([1.0, 1.0, 1.0]),
        "boost": np.array([1.0, 1.0, 1.0]),
    }
    spec = {"tail_weight": 1.0, "addon_weight": 0.0, "boost_weight": 0.0}

    series, risk_days = module._dynamic_blend(components, spec, 0.0, 0.05, 0.0, 0.5)

    assert series.round(6).tolist() == [0.9, 0.9, 0.9]
    assert risk_days == 2


def test_drawdown_throttle_variant_names_are_stable() -> None:
    module = _load_drawdown_module()

    assert module._variant("static", 0.25, 0.0, 1.0) == "ddthr_static_base25"
    assert module._variant("dd", 0.25, 0.015, 0.5) == "ddthr_t15_scale50_base25"
