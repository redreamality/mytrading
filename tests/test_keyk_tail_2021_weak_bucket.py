from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_module():
    path = Path("scripts/research/analyze_keyk_tail_2021_weak_bucket.py").resolve()
    spec = importlib.util.spec_from_file_location("analyze_keyk_tail_2021_weak_bucket", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_score_bin_groups_low_to_high_scores() -> None:
    module = _load_module()

    assert module._score_bin(19.9) == "<=20"
    assert module._score_bin(23.5) == "20-24"
    assert module._score_bin(27.5) == "24-28"
    assert module._score_bin(31.9) == "28-32"


def test_weak_windows_compare_tail_against_base() -> None:
    module = _load_module()
    rows = [
        {"variant": "scoreexit_base_w0", "window": "202107_202112", "start": "2021-07-01", "end": "2021-12-31", "total_return": "-0.03"},
        {"variant": "score_lte32_time120_w10", "window": "202107_202112", "start": "2021-07-01", "end": "2021-12-31", "tail_weight": "0.10", "total_return": "-0.02", "max_drawdown": "0.04", "base_trades": "2", "tail_trades": "3"},
    ]

    result = module._weak_windows(rows, 2021, ("score_lte32_time120_w10",))

    assert abs(result[0]["tail_delta_return"] - 0.01) < 1e-9
    assert abs(result[0]["tail_delta_per_10pct"] - 0.01) < 1e-9


def test_accepted_respects_max_positions_on_buy_date() -> None:
    module = _load_module()
    trades = [
        {"code": "a", "buy_date": "2021-07-01", "sell_date": "2021-08-01"},
        {"code": "b", "buy_date": "2021-07-02", "sell_date": "2021-08-01"},
        {"code": "c", "buy_date": "2021-07-03", "sell_date": "2021-08-01"},
    ]

    accepted = module._accepted(trades, max_positions=2)

    assert [row["code"] for row in accepted] == ["a", "b"]
