# ABOUTME: 前复权调整算法，将不复权 K 线数据通过除权除息信息计算前复权价格。
from __future__ import annotations

import pandas as pd


def adjust_before_mootdx(bfq_data: pd.DataFrame, xdxr_data: pd.DataFrame) -> pd.DataFrame:
    """
    前复权调整算法（来源：StockTradebyZ/fetch_kline.py，做了最小改写以适配本仓库风格）。
    """
    if xdxr_data is None or xdxr_data.empty:
        return bfq_data.copy()

    result = bfq_data.copy().reset_index(drop=True)

    if "datetime" in result.columns:
        result["date"] = pd.to_datetime(result["datetime"], errors="coerce")
    elif all(col in result.columns for col in ["year", "month", "day"]):
        result["date"] = pd.to_datetime(result[["year", "month", "day"]], errors="coerce")

    xdxr_copy = xdxr_data.copy().reset_index(drop=True)
    if all(col in xdxr_copy.columns for col in ["year", "month", "day"]):
        xdxr_copy["date"] = pd.to_datetime(xdxr_copy[["year", "month", "day"]], errors="coerce")

    result = result.sort_values("date")
    xdxr_copy = xdxr_copy.sort_values("date")

    def safe_float(value, default: float = 0.0) -> float:
        if value is None or pd.isna(value):
            return default
        try:
            return float(value)
        except (ValueError, TypeError):
            return default

    for _, xdxr_row in xdxr_copy.iterrows():
        xdxr_date = xdxr_row.get("date")
        if pd.isna(xdxr_date):
            continue

        fenhong = safe_float(xdxr_row.get("fenhong", 0))
        peigujia = safe_float(xdxr_row.get("peigujia", 0))
        songzhuangu = safe_float(xdxr_row.get("songzhuangu", 0))
        peigu = safe_float(xdxr_row.get("peigu", 0))

        mask = result["date"] < xdxr_date
        if not mask.any():
            continue

        if "close" not in result.columns:
            continue

        close_series = pd.to_numeric(result.loc[mask, "close"], errors="coerce")
        if close_series.empty:
            continue
        last_close = float(close_series.iloc[-1])
        if last_close <= 0:
            continue

        # 前复权因子
        try:
            factor = (last_close - fenhong + peigu * peigujia) / (last_close + peigu + songzhuangu)
        except Exception:
            continue

        if not (0 < factor < 10):
            continue

        for col in ["open", "high", "low", "close"]:
            if col in result.columns:
                result.loc[mask, col] = pd.to_numeric(result.loc[mask, col], errors="coerce") * factor

    return result
