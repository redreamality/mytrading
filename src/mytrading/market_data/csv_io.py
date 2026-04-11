# ABOUTME: 统一的 CSV 读写工具，供 market_data 各模块复用，避免每个文件重复 ensure_dir + encoding 样板代码。
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from mytrading.io_utils import ensure_dir


def read_csv(path: Path, **kwargs: Any) -> pd.DataFrame:
    """Read a market-data CSV with utf-8-sig encoding.

    Extra keyword arguments are forwarded to ``pd.read_csv``.
    """
    kwargs.setdefault("encoding", "utf-8-sig")
    return pd.read_csv(path, **kwargs)


def write_csv(path: Path, df: pd.DataFrame) -> None:
    """Write a DataFrame to CSV with utf-8-sig encoding (Excel-friendly)."""
    ensure_dir(path.parent)
    df.to_csv(path, index=False, encoding="utf-8-sig")
