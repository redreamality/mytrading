from __future__ import annotations

import re


_UNIT_MAP = {"亿": 1e8, "万": 1e4}
_NUM_UNIT_RE = re.compile(r"^(-?\d+(?:\.\d+)?)(亿|万)?$")


def parse_amount(raw: object) -> float:
    if raw is None or raw is False:
        return float("nan")
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip().replace(",", "")
    if not text or text in {"False", "None", "--", "-"}:
        return float("nan")
    m = _NUM_UNIT_RE.match(text)
    if not m:
        return float("nan")
    value = float(m.group(1))
    unit = m.group(2)
    if unit in _UNIT_MAP:
        value *= _UNIT_MAP[unit]
    return value
