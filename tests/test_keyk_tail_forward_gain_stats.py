from __future__ import annotations

import importlib.util
import sys
from types import SimpleNamespace
from pathlib import Path

import pandas as pd


def _load_module():
    path = Path("scripts/research/analyze_keyk_tail_forward_gain_stats.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_event_row_requires_full_forward_window() -> None:
    module = _load_module()
    df = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=31, freq="D"),
            "open": [10.0] * 31,
            "high": [10.0 + i for i in range(31)],
            "low": [9.0] * 31,
            "close": [10.0] * 31,
            "volume": [1000] * 31,
        }
    )
    trade = {
        "code": "000001",
        "buy_signal_date": "2024-01-01",
        "buy_date": "2024-01-01",
        "buy_price": 10.0,
        "variant": "time60",
        "return": 0.0,
        "score": 1.0,
    }

    row = module._event_row(df, trade, 0, "case")

    assert row["valid_30d"] is True
    assert row["max_gain_30d"] == 3.0
    assert row["days_to_max_30d"] == 30
    assert row["valid_60d"] is False
    assert pd.isna(row["max_gain_60d"])


def test_addon_variant_rows_labels_followthrough_addon(monkeypatch) -> None:
    module = _load_module()
    args = SimpleNamespace(data_root="data", adjust="hfq", addon_rules="10:0.03")
    trades = [{"code": "000001"}]
    addon = {"code": "000001", "buy_date": "2024-01-02"}

    monkeypatch.setattr(module.follow_exit, "_load_prices", lambda root, adjust, rows: {"000001": object()})
    monkeypatch.setattr(module.follow_exit, "_rules", lambda raw: [("d10_g3", 10, 0.03)])
    monkeypatch.setattr(module.follow_addon, "_trade_sets", lambda rows, prices, rules: {"d10_g3": [addon]})

    variants = module._addon_variant_rows(trades, args)

    assert variants == {"ftadd_d10_g3_addon_entry": [addon]}
