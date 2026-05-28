from __future__ import annotations

import time
from collections import Counter
from pathlib import Path

import pandas as pd

from rq2.sector_index import build_stock_to_industry_map, lookup_industry
from rq2.sources.akshare_financials import (
    check_earnings_confirmation,
    fetch_quarterly_financials,
)
from rq2.sources.juchao import search_price_announcements


def step1_signal_pool(
    keywords: tuple[str, ...],
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    raw = search_price_announcements(
        keywords=keywords,
        start_date=start_date,
        end_date=end_date,
    )
    if raw.empty:
        return raw
    raw["announcement_date"] = pd.to_datetime(raw["announcement_date"], errors="coerce")
    latest = (
        raw.sort_values("announcement_date", ascending=False)
        .drop_duplicates(subset=["stock_code"], keep="first")
        .reset_index(drop=True)
    )
    return latest.rename(
        columns={
            "announcement_date": "latest_announcement_date",
            "title": "latest_announcement_title",
        }
    )


def step2_industry_map(
    pool: pd.DataFrame,
    cache_dir: Path,
    *,
    force_refresh: bool = False,
) -> pd.DataFrame:
    if pool.empty:
        return pool.assign(industry=[], industry_confirmed=[])
    mapping = build_stock_to_industry_map(cache_dir, force_refresh=force_refresh)
    pool = pool.copy()
    pool["industry"] = pool["stock_code"].map(lambda c: lookup_industry(c, mapping))
    counts = Counter(pool["industry"])
    pool["industry_confirmed"] = pool["industry"].map(
        lambda ind: bool(ind != "未知" and counts[ind] >= 2)
    )
    return pool


def step3_earnings_confirmation(
    pool: pd.DataFrame,
    *,
    lookback_quarters: int = 6,
    min_confirmation_score: int = 3,
) -> pd.DataFrame:
    if pool.empty:
        cols = list(pool.columns) + [
            "confirmation_score",
            "gross_margin_rising",
            "revenue_growing",
            "dnrnp_growing",
            "ocf_healthy",
        ]
        return pd.DataFrame(columns=cols)

    records: list[dict] = []
    for code in pool["stock_code"]:
        df = fetch_quarterly_financials(code, lookback_quarters=lookback_quarters)
        confirmation = check_earnings_confirmation(df)
        records.append({"stock_code": code, **confirmation})
    confirmations = pd.DataFrame(records)
    merged = pool.merge(confirmations, on="stock_code", how="left")
    return merged[merged["confirmation_score"] >= min_confirmation_score].reset_index(drop=True)


def step4_valuation_tag(
    pool: pd.DataFrame,
    *,
    enabled: bool = True,
) -> pd.DataFrame:
    pool = pool.copy()
    if pool.empty or not enabled:
        pool["last_close"] = None
        pool["pe_ttm"] = None
        pool["pe_3y_percentile"] = None
        pool["notes"] = ""
        return pool

    closes, pes = [], []
    for code in pool["stock_code"]:
        close, pe = _fetch_valuation_snapshot(code)
        closes.append(close)
        pes.append(pe)
    pool["last_close"] = closes
    pool["pe_ttm"] = pes
    pool["pe_3y_percentile"] = None
    pool["notes"] = ""
    return pool


def _fetch_valuation_snapshot(stock_code: str) -> tuple[float | None, float | None]:
    import akshare as ak

    for attempt in range(3):
        try:
            df = ak.stock_individual_info_em(symbol=stock_code)
            mapping = dict(zip(df["item"], df["value"]))
            close = _safe_float(mapping.get("最新", mapping.get("最新价")))
            pe = _safe_float(mapping.get("市盈率(动)"))
            return close, pe
        except Exception:
            if attempt == 2:
                return None, None
            time.sleep(1.5)
    return None, None


def _safe_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return None if pd.isna(result) else result
