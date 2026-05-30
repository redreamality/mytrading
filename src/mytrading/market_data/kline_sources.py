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

    try:
        raw = ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=start,
            end_date=end,
            adjust=ak_adjust,
        )
    except Exception:
        raw = pd.DataFrame()
    if raw is None or len(raw) == 0:
        for fetcher in (fetch_kline_eastmoney, fetch_kline_sina_daily):
            try:
                fallback = fetcher(code=code, start=start, end=end, adjust=adjust)
            except Exception:
                fallback = pd.DataFrame()
            if fallback is not None and not fallback.empty:
                return fallback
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


def fetch_kline_eastmoney(*, code: str, start: str, end: str, adjust: str) -> pd.DataFrame:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)
    secid = f"{1 if code.startswith(('5', '6', '9')) else 0}.{code}"
    fqt = {"none": "0", "qfq": "1", "hfq": "2"}[adjust]

    import requests

    response = requests.get(
        "https://push2his.eastmoney.com/api/qt/stock/kline/get",
        params={
            "secid": secid,
            "ut": "fa5fd1943c7b386f172d6893dbfba10b",
            "fields1": "f1,f2,f3,f4,f5,f6",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
            "klt": "101",
            "fqt": fqt,
            "beg": start,
            "end": end,
        },
        headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://quote.eastmoney.com/",
        },
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json().get("data") or {}
    rows = []
    for item in payload.get("klines") or []:
        parts = str(item).split(",")
        if len(parts) < 11:
            continue
        rows.append(
            {
                "date": parts[0],
                "open": parts[1],
                "close": parts[2],
                "high": parts[3],
                "low": parts[4],
                "volume": parts[5],
                "amount": parts[6],
                "turnover_rate": parts[10],
            }
        )
    if not rows:
        return pd.DataFrame()
    return standardize_kline_df(pd.DataFrame(rows))


def fetch_kline_sina_daily(*, code: str, start: str, end: str, adjust: str) -> pd.DataFrame:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)
    market = "bj" if code.startswith(("4", "8", "9")) else ("sh" if code.startswith(("5", "6")) else "sz")
    ak_adjust = "" if adjust == "none" else adjust

    import akshare as ak

    raw = ak.stock_zh_a_daily(
        symbol=f"{market}{code}",
        start_date=start,
        end_date=end,
        adjust=ak_adjust,
    )
    if raw is None or len(raw) == 0:
        return pd.DataFrame()

    raw = raw.rename(columns={"turnover": "turnover_rate"})
    if "volume" in raw.columns:
        raw["volume"] = pd.to_numeric(raw["volume"], errors="coerce") / 100
    if "turnover_rate" in raw.columns:
        raw["turnover_rate"] = pd.to_numeric(raw["turnover_rate"], errors="coerce") * 100
    return standardize_kline_df(raw)
