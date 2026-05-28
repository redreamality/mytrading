from __future__ import annotations

from pathlib import Path

import pandas as pd

from mytrading.market_data.paths import MarketDataPaths, normalize_cn_equity_code


HS300_INDEX_CODE = "sh000300"
DEFAULT_MYTRADING_DATA_ROOT = Path("data")


def load_stock_kline(
    code: str,
    *,
    data_root: Path = DEFAULT_MYTRADING_DATA_ROOT,
) -> pd.DataFrame:
    paths = MarketDataPaths(data_root=Path(data_root))
    csv_path = paths.kline_day_path(code=normalize_cn_equity_code(code), adjust="qfq")
    return _read_kline_csv(csv_path)


def load_index_kline(
    *,
    symbol: str = HS300_INDEX_CODE,
    data_root: Path = DEFAULT_MYTRADING_DATA_ROOT,
) -> pd.DataFrame:
    paths = MarketDataPaths(data_root=Path(data_root))
    csv_path = paths.index_path(code=symbol)
    return _read_kline_csv(csv_path)


def _read_kline_csv(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        return pd.DataFrame(columns=["date", "close"])
    try:
        raw = pd.read_csv(csv_path, usecols=lambda c: c in {"date", "close"})
    except Exception:
        return pd.DataFrame(columns=["date", "close"])
    raw["date"] = pd.to_datetime(raw["date"], errors="coerce")
    raw["close"] = pd.to_numeric(raw["close"], errors="coerce")
    return raw.dropna(subset=["date", "close"]).sort_values("date").reset_index(drop=True)
