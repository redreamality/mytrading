from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Sequence

from mytrading.market_data.active_market_transport import (
    AUTH_FRAME_ENV,
    DEFAULT_PORT,
    connect_and_auth,
    query_kline,
)


def fetch_latest_0amv_daily(
    *,
    auth_frame: Path | str | None = None,
    remotes: str | Sequence[str] | None = None,
    port: int = DEFAULT_PORT,
    connect_timeout: float = 5.0,
    auth_timeout: float = 2.0,
    query_timeout: float = 8.0,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    sock, remote, actions = connect_and_auth(
        auth_frame=auth_frame,
        remotes=remotes,
        port=port,
        connect_timeout=connect_timeout,
        auth_timeout=auth_timeout,
    )
    try:
        metadata, rows = query_kline(sock, seq=417, date=20991231, num=-1, timeout=query_timeout)
    finally:
        sock.close()
    metadata = dict(metadata)
    metadata.update({"remote": remote, "auth_actions": actions})
    return metadata, rows


def fetch_0amv_daily_history(
    *,
    auth_frame: Path | str | None = None,
    remotes: str | Sequence[str] | None = None,
    port: int = DEFAULT_PORT,
    connect_timeout: float = 5.0,
    auth_timeout: float = 2.0,
    query_timeout: float = 8.0,
    page_size: int = 550,
    page_sleep: float = 0.15,
    max_pages: int = 100,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    by_date: dict[int, dict[str, Any]] = {}
    pages: list[dict[str, Any]] = []
    next_date = 20991231
    seq = 417
    repeated_oldest: int | None = None
    sock, remote, actions = connect_and_auth(
        auth_frame=auth_frame,
        remotes=remotes,
        port=port,
        connect_timeout=connect_timeout,
        auth_timeout=auth_timeout,
    )
    try:
        for page in range(1, max_pages + 1):
            _metadata, rows = query_kline(sock, seq=seq, date=next_date, num=-abs(page_size), timeout=query_timeout)
            seq += 1
            if not rows:
                break
            oldest, newest, new_rows = _merge_page(by_date, rows)
            pages.append({"page": page, "rows": len(rows), "new_rows": new_rows, "oldest": oldest, "newest": newest})
            if new_rows == 0 or oldest == repeated_oldest or len(rows) < abs(page_size):
                break
            repeated_oldest = oldest
            next_date = oldest
            if page_sleep > 0:
                time.sleep(page_sleep)
        else:
            raise RuntimeError(f"reached max_pages={max_pages} before pagination stopped")
    finally:
        sock.close()
    rows = [by_date[key] for key in sorted(by_date)]
    metadata = {"remote": remote, "auth_actions": actions, "pages": pages, "row_count": len(rows)}
    return metadata, rows


def _merge_page(by_date: dict[int, dict[str, Any]], rows: list[dict[str, Any]]) -> tuple[int, int, int]:
    dates = [int(row["date"]) for row in rows if row.get("date") is not None]
    oldest = min(dates)
    newest = max(dates)
    new_rows = 0
    for row in rows:
        value = row.get("date")
        if value is None:
            continue
        key = int(value)
        if key not in by_date:
            new_rows += 1
        by_date[key] = row
    return oldest, newest, new_rows
