from __future__ import annotations

from datetime import date, datetime


def parse_date(value: str) -> date:
    value = value.strip().lower()
    if value in {"today", "now"}:
        return date.today()
    return datetime.strptime(value, "%Y-%m-%d").date()

