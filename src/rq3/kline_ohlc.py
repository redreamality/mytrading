"""rq3 K 线加载: 复用 rq2 路径解析, 但额外保留 high(52 周回撤拉伸度量需要)。

rq2.kline_loader 只取 date/close, 不够 stretch_covariate 用; 本模块带 high。
date 列统一 pd.to_datetime(可能是 datetime64 或 string)。
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from mytrading.market_data.paths import MarketDataPaths, normalize_cn_equity_code
from rq2.kline_loader import DEFAULT_MYTRADING_DATA_ROOT, HS300_INDEX_CODE

_KEEP = {"date", "high", "close"}


def load_stock_ohlc(code: str, *, data_root: Path = DEFAULT_MYTRADING_DATA_ROOT) -> pd.DataFrame:
    paths = MarketDataPaths(data_root=Path(data_root))
    return _read(paths.kline_day_path(code=normalize_cn_equity_code(code), adjust="qfq"))


def load_index_ohlc(
    *,
    symbol: str = HS300_INDEX_CODE,
    data_root: Path = DEFAULT_MYTRADING_DATA_ROOT,
) -> pd.DataFrame:
    paths = MarketDataPaths(data_root=Path(data_root))
    return _read(paths.index_path(code=symbol))


def _read(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        return pd.DataFrame(columns=["date", "high", "close"])
    try:
        raw = pd.read_csv(csv_path, usecols=lambda c: c in _KEEP)
    except Exception:
        return pd.DataFrame(columns=["date", "high", "close"])
    raw["date"] = pd.to_datetime(raw["date"], errors="coerce")
    for col in ("high", "close"):
        if col in raw.columns:
            raw[col] = pd.to_numeric(raw[col], errors="coerce")
    if "high" not in raw.columns:
        raw["high"] = raw.get("close")
    return raw.dropna(subset=["date", "close"]).sort_values("date").reset_index(drop=True)
