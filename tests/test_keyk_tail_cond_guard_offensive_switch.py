from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_module():
    path = Path("scripts/research/switch_keyk_tail_cond_guard_offensive_weight.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("switch_keyk_tail_cond_guard_offensive_weight", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _row(variant: str, window: str, ret: float) -> dict[str, object]:
    return {
        "variant": variant,
        "window": window,
        "start": "2024-01-01",
        "end": "2024-06-30",
        "total_return": ret,
        "max_drawdown": 0.01,
        "sharpe_ratio": 1.0,
        "total_trades": 3,
    }


def test_switch_rows_uses_offensive_only_when_rule_passes() -> None:
    module = _load_module()
    default = module.DEFAULT_VARIANT
    offensive = module.OFFENSIVE_VARIANT
    rows = [_row(default, "a", 0.01), _row(default, "b", 0.02), _row(offensive, "a", 0.03), _row(offensive, "b", -0.01)]
    by_key = {(row["variant"], row["window"]): row for row in rows}
    enriched = [
        {**_row(default, "a", 0.01), "risk_on": True},
        {**_row(default, "b", 0.02), "risk_on": False},
    ]

    switched, diag = module._switch_rows(enriched, by_key, default, offensive, "risk_on", ("risk_on",))

    assert [row["chosen_variant"] for row in switched] == [offensive, default]
    assert [row["total_return"] for row in switched] == [0.03, 0.02]
    assert diag["offensive_windows"] == 1
    assert diag["offensive_positive_windows"] == 1
    assert diag["offensive_loss_windows"] == 0


def test_rules_can_be_limited_by_name() -> None:
    module = _load_module()

    rules = module._rules("zz500_ret60_ge0,missing_rule")

    assert rules == (("zz500_ret60_ge0", ("sh000905_ret60_ge0",)),)
