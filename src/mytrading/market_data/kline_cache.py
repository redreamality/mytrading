# ABOUTME: K 线 CSV 缓存读写操作，包括快速日期范围检测和行数统计。
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from mytrading.market_data.csv_io import read_csv, write_csv
from mytrading.market_data.date_utils import parse_iso_date
from mytrading.market_data.schema import standardize_kline_df


def csv_count_rows_up_to(path: Path, *, max_rows: int) -> int:
    """
    Count data rows (excluding header) up to max_rows. Returns <= max_rows.
    """
    n = 0
    with path.open("r", encoding="utf-8-sig", errors="ignore") as f:
        _ = f.readline()  # header
        for line in f:
            if line.strip():
                n += 1
                if n >= max_rows:
                    return n
    return n


def csv_first_last_date(path: Path) -> tuple[dt.date, dt.date] | None:
    """
    Fast path for sorted CSV with first column 'date' in YYYY-MM-DD.
    """
    first: dt.date | None = None
    last: dt.date | None = None

    with path.open("r", encoding="utf-8-sig", errors="ignore") as f:
        header = f.readline()
        if not header:
            return None
        for line in f:
            if not line.strip():
                continue
            parts = line.split(",", 1)
            first = parse_iso_date(parts[0])
            break

    if first is None:
        return None

    # read tail
    with path.open("rb") as fbin:
        fbin.seek(0, 2)
        size = fbin.tell()
        chunk = min(size, 64 * 1024)
        fbin.seek(-chunk, 2)
        data = fbin.read(chunk)

    lines = [ln for ln in data.splitlines() if ln.strip()]
    for ln in reversed(lines):
        try:
            text = ln.decode("utf-8-sig", errors="ignore")
        except Exception:
            continue
        parts = text.split(",", 1)
        cand = parse_iso_date(parts[0])
        if cand is not None:
            last = cand
            break

    if last is None:
        return None

    return first, last


def read_kline_csv(path: Path) -> pd.DataFrame:
    return standardize_kline_df(read_csv(path))


def write_kline_csv(path: Path, df: pd.DataFrame) -> None:
    write_csv(path, df)
