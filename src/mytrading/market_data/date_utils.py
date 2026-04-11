# ABOUTME: 日期工具函数，提供 parse_date / to_yyyymmdd / parse_iso_date 供 market_data 各模块复用。
from __future__ import annotations

import datetime as dt


def parse_date(value: str) -> dt.date:
    """Parse date string to date object.

    Accepts YYYY-MM-DD, YYYYMMDD, or 'today'.
    """
    s = str(value).strip()
    if not s:
        raise ValueError("date is empty")
    if s.lower() == "today":
        return dt.date.today()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError("date must be YYYY-MM-DD, YYYYMMDD, or 'today'")


def to_yyyymmdd(d: dt.date) -> str:
    """Format a date as YYYYMMDD string."""
    return d.strftime("%Y%m%d")


def parse_iso_date(s: str) -> dt.date | None:
    """Parse an ISO date (YYYY-MM-DD). Returns None on failure."""
    s = s.strip()
    if not s:
        return None
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None
