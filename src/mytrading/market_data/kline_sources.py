# ABOUTME: K 线数据源抓取，支持 mootdx 和 akshare 双数据源，包含重试逻辑和前复权处理。
from __future__ import annotations

import pandas as pd

from mytrading.market_data.kline_adjustment import adjust_before_mootdx
from mytrading.market_data.network import _force_disable_proxies
from mytrading.market_data.paths import normalize_adjust, normalize_cn_equity_code
from mytrading.market_data.schema import standardize_kline_df

_force_disable_proxies()

_process_mootdx_client = None


def _mootdx_client():
    global _process_mootdx_client
    from mootdx.quotes import Quotes

    if _process_mootdx_client is None:
        _process_mootdx_client = Quotes.factory(market="std")
    return _process_mootdx_client


def fetch_kline_mootdx(
    *, code: str, start: str, end: str, adjust: str, max_retries: int = 2
) -> pd.DataFrame:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)

    start_ts = pd.to_datetime(start, format="%Y%m%d")
    end_ts = pd.to_datetime(end, format="%Y%m%d")

    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            client = _mootdx_client()
            if adjust == "qfq":
                bfq = client.bars(symbol=code, frequency=9)  # type: ignore[arg-type]
                if bfq is None or len(bfq) == 0:
                    return pd.DataFrame()
                try:
                    xdxr = client.xdxr(symbol=code)  # type: ignore[arg-type]
                except Exception:
                    xdxr = None
                if xdxr is not None and len(xdxr) > 0:
                    df = adjust_before_mootdx(bfq, xdxr)
                else:
                    df = bfq
            else:
                mootdx_adjust = None if adjust == "none" else adjust
                df = client.bars(symbol=code, frequency=9, adjust=mootdx_adjust)  # type: ignore[arg-type]

            if df is None or len(df) == 0:
                return pd.DataFrame()

            df = df.rename(
                columns={
                    "datetime": "date",
                    "vol": "volume",
                }
            )
            df = df.loc[:, ~df.columns.duplicated()]
            df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
            df = df[(df["date"] >= start_ts) & (df["date"] <= end_ts)].copy()
            df = df.rename(columns={"date": "datetime"})  # for standardize_kline_df date inference
            df = standardize_kline_df(df)
            return df
        except Exception as e:
            last_error = e
            if attempt < max_retries:
                import time
                time.sleep(0.1 * (attempt + 1))  # 递增等待
                continue
            break

    if last_error is not None:
        raise last_error
    return pd.DataFrame()


def fetch_kline_akshare(*, code: str, start: str, end: str, adjust: str) -> pd.DataFrame:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)
    ak_adjust = "" if adjust == "none" else adjust

    import akshare as ak

    raw = ak.stock_zh_a_hist(
        symbol=code,
        period="daily",
        start_date=start,
        end_date=end,
        adjust=ak_adjust,
    )
    if raw is None or len(raw) == 0:
        return pd.DataFrame()

    col_map = {
        "日期": "date",
        "开盘": "open",
        "最高": "high",
        "最低": "low",
        "收盘": "close",
        "成交量": "volume",
        "成交额": "amount",
        "换手率": "turnover_rate",
    }
    raw = raw.rename(columns=col_map)
    df = standardize_kline_df(raw)
    return df
