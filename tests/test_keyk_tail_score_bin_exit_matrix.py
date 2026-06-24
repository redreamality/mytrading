from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_module():
    path = Path("scripts/research/blend_keyk_tail_score_bin_exit_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_score_bin_exit_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_choose_variant_applies_low_score_rules() -> None:
    module = _load_module()

    assert module._choose_variant(23.9, "le24_skip_else_time120") is None
    assert module._choose_variant(23.9, "le24_time60_else_time120") == "time60"
    assert module._choose_variant(24.1, "le24_time60_else_time120") == "time120"
    assert module._choose_variant(19.9, "le20_skip_20p24_time60_else_time120") is None
    assert module._choose_variant(22.0, "le20_skip_20p24_time60_else_time120") == "time60"


def test_selected_trades_choose_one_exit_variant_per_signal() -> None:
    module = _load_module()
    grouped = {
        ("000001", "2021-01-01"): {
            "time60": {"variant": "time60", "score": 22.0, "code": "000001"},
            "time120": {"variant": "time120", "score": 22.0, "code": "000001"},
        },
        ("000002", "2021-01-02"): {
            "time60": {"variant": "time60", "score": 28.0, "code": "000002"},
            "time120": {"variant": "time120", "score": 28.0, "code": "000002"},
        },
    }

    selected = module._selected_trades(grouped, "le24_time60_else_time120")

    assert [(row["code"], row["variant"]) for row in selected] == [("000001", "time60"), ("000002", "time120")]
