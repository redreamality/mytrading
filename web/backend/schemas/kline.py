"""K 线 API 数据模型。

Feature #39: GET /api/kline/{code} K 线 API
"""
from __future__ import annotations

from pydantic import BaseModel


class KlineBar(BaseModel):
    """单根 K 线数据。"""

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


class IndicatorSeries(BaseModel):
    """技术指标序列。"""

    name: str  # e.g. "BBI", "K", "D", "J", "DIF"
    values: list[float | None]


class KlineResponse(BaseModel):
    """K 线 API 响应。"""

    code: str
    kline_data: list[KlineBar]
    indicators: list[IndicatorSeries]
    signal_date: str | None = None
