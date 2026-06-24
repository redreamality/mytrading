from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def _load_module():
    path = Path("scripts/research/blend_keyk_tail_followthrough_addon_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _prices() -> pd.DataFrame:
    df = pd.DataFrame({
        "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"]).date,
        "open": [10.0, 10.1, 10.4, 10.7, 11.0],
        "high": [10.0, 10.2, 10.6, 10.9, 11.2],
        "close": [10.0, 10.1, 10.5, 10.8, 11.0],
    })
    return df.set_index("date", drop=False)


def _trade() -> dict:
    return {
        "code": "000001",
        "buy_date": "2024-01-02",
        "sell_date": "2024-01-08",
        "buy_price": 10.0,
        "sell_price": 11.0,
        "return": 0.10,
        "holding_days": 4,
    }


def test_addon_trade_buys_on_first_followthrough_close() -> None:
    module = _load_module()

    addon = module._addon_trade(_trade(), _prices(), 2, 0.05)

    assert addon["trigger_date"] == "2024-01-04"
    assert addon["buy_date"] == "2024-01-05"
    assert addon["buy_price"] == 10.7
    assert round(addon["return"], 6) == round(11.0 / 10.7 - 1.0, 6)
    assert addon["source_buy_date"] == "2024-01-02"


def test_addon_trade_skips_when_threshold_not_hit() -> None:
    module = _load_module()

    addon = module._addon_trade(_trade(), _prices(), 2, 0.08)

    assert addon is None


def test_blend_uses_base_tail_and_addon_weights() -> None:
    module = _load_module()
    base = [{"point": "daily", "equity": 1.0}, {"point": "daily", "equity": 1.1}]

    series = module._blend(base, np.array([1.2, 1.3]), np.array([1.5, 1.6]), 0.10, 0.05)

    assert series.round(6).tolist() == [1.045, 1.145]


def test_scoreboard_includes_followthrough_addon_source() -> None:
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    assert any(name == "followthrough_addon" for name, _path in module.SOURCES)


def test_profile_export_parses_followthrough_addon_params() -> None:
    path = Path("scripts/research/export_keyk_tail_candidate_profiles.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    params = module._parameters("ftadd_d10_g3_tail10_plus5")

    assert params["observe_days"] == 10
    assert params["min_follow_gain"] == 0.03
    assert params["tail_weight"] == 0.10
    assert params["addon_weight"] == 0.05


def test_promotion_audit_defaults_include_addon_robustness() -> None:
    path = Path("scripts/research/audit_keyk_tail_profile_promotion.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    assert "keyk_tail_followthrough_addon_candidate_robustness/leave_one_year_out.csv" in module.DEFAULT_LEAVE_ONE
    assert "keyk_tail_followthrough_addon_candidate_robustness/downside_concentration.csv" in module.DEFAULT_DOWNSIDE
