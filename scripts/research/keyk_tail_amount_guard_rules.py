from __future__ import annotations

from typing import Any

import pandas as pd

import blend_keyk_tail_guard_matrix as tail_guard


AMOUNT_RULE = {"amount_billion": ("<=", 3.3)}
CONDITIONAL_GUARDS = {
    "amount_lte33_if_zz500_ret60_ge5": 0.05,
    "amount_lte33_if_zz500_ret60_ge8": 0.08,
    "amount_lte33_if_zz500_ret60_ge10": 0.10,
}


def guard_specs(raw: str) -> list[tuple[str, dict[str, tuple[str, float]]]]:
    specs = dict(tail_guard._filter_specs())
    specs.update({name: {} for name in CONDITIONAL_GUARDS})
    return [(name, specs[name]) for name in raw.split(",") if name in specs]


def passes(row: dict[str, Any], guard: str, rules: dict[str, tuple[str, float]]) -> bool:
    threshold = CONDITIONAL_GUARDS.get(guard)
    if threshold is None:
        return tail_guard._passes(row, rules)
    ret60 = row.get("sh000905_ret60")
    if ret60 is None or pd.isna(ret60):
        return False
    if float(ret60) < threshold:
        return True
    return tail_guard._passes(row, AMOUNT_RULE)
