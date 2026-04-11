# ABOUTME: K 线数据加载工具，从本地 CSV 缓存批量加载 K 线 DataFrame，供 CLI 模块复用。
from __future__ import annotations

import logging

import pandas as pd

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df

logger = logging.getLogger(__name__)


def load_kline_data(
    paths: MarketDataPaths,
    adjust: str = "qfq",
    limit: int | None = None,
) -> dict[str, pd.DataFrame]:
    """加载 K 线数据

    Parameters
    ----------
    paths : MarketDataPaths
        数据路径管理器
    adjust : str
        复权类型
    limit : int | None
        限制加载的股票数量

    Returns
    -------
    dict[str, pd.DataFrame]
        股票代码到 K 线数据的映射
    """
    kline_dir = paths.kline_day_dir / adjust
    if not kline_dir.exists():
        logger.warning(f"Kline directory not found: {kline_dir}")
        return {}

    data: dict[str, pd.DataFrame] = {}
    csv_files = list(kline_dir.glob("*.csv"))

    if limit and limit > 0:
        csv_files = csv_files[:limit]

    for csv_path in csv_files:
        code = csv_path.stem
        try:
            df = pd.read_csv(csv_path)
            df = standardize_kline_df(df)
            data[code] = df
        except Exception as e:
            logger.debug(f"Failed to load {code}: {e}")
            continue

    return data
