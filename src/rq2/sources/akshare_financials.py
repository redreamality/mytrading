from __future__ import annotations

import re
from pathlib import Path

import akshare as ak
import pandas as pd


_UNIT_MAP = {"亿": 1e8, "万": 1e4}
_PCT_RE = re.compile(r"^-?\d+(\.\d+)?%$")
_NUM_UNIT_RE = re.compile(r"^(-?\d+(?:\.\d+)?)(亿|万)?$")


def _parse_amount(raw: object) -> float:
    if raw is None or raw is False:
        return float("nan")
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip()
    if not text or text in {"False", "None", "--"}:
        return float("nan")
    m = _NUM_UNIT_RE.match(text)
    if not m:
        return float("nan")
    value = float(m.group(1))
    unit = m.group(2)
    if unit in _UNIT_MAP:
        value *= _UNIT_MAP[unit]
    return value


def _parse_percent(raw: object) -> float:
    if raw is None or raw is False:
        return float("nan")
    text = str(raw).strip()
    if not _PCT_RE.match(text):
        return float("nan")
    return float(text[:-1]) / 100.0


def _parse_float(raw: object) -> float:
    if raw is None or raw is False:
        return float("nan")
    try:
        return float(raw)
    except (TypeError, ValueError):
        return float("nan")


def _normalize_ths_frame(raw: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame()
    df["report_period"] = pd.to_datetime(raw["报告期"], errors="coerce")
    df["revenue"] = raw["营业总收入"].map(_parse_amount)
    df["revenue_yoy"] = raw["营业总收入同比增长率"].map(_parse_percent)
    df["gross_margin"] = raw["销售毛利率"].map(_parse_percent)
    df["net_profit"] = raw["净利润"].map(_parse_amount)
    df["deduct_non_recurring_net_profit"] = raw["扣非净利润"].map(_parse_amount)
    df["deduct_nrnp_yoy"] = raw["扣非净利润同比增长率"].map(_parse_percent)
    df["eps"] = raw["基本每股收益"].map(_parse_float)
    df["ocf_per_share"] = raw["每股经营现金流"].map(_parse_float)
    # 单季现金流 = 每股现金流 * (净利 / EPS) ≈ 总股本 × 每股现金流；当 EPS 缺失时退化为 NaN
    shares_proxy = df["net_profit"] / df["eps"]
    df["operating_cash_flow"] = df["ocf_per_share"] * shares_proxy
    df["ocf_to_net_profit_ratio"] = df["ocf_per_share"] / df["eps"]
    return df.dropna(subset=["report_period"]).sort_values("report_period").reset_index(drop=True)


def fetch_quarterly_financials(stock_code: str, lookback_quarters: int = 6) -> pd.DataFrame:
    raw = ak.stock_financial_abstract_ths(symbol=stock_code, indicator="按单季度")
    if raw is None or raw.empty:
        return pd.DataFrame()
    normalized = _normalize_ths_frame(raw)
    return normalized.tail(lookback_quarters).reset_index(drop=True)


def check_earnings_confirmation(df: pd.DataFrame) -> dict:
    if df is None or df.empty:
        return _empty_confirmation()

    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else None

    gross_curr = latest.get("gross_margin", float("nan"))
    gross_prev = prev["gross_margin"] if prev is not None else float("nan")
    gm_delta = gross_curr - gross_prev if pd.notna(gross_curr) and pd.notna(gross_prev) else float("nan")
    gm_rising = bool(pd.notna(gm_delta) and gm_delta > 0)

    revenue_yoy = latest.get("revenue_yoy", float("nan"))
    revenue_growing = bool(pd.notna(revenue_yoy) and revenue_yoy > 0)

    dnrnp_yoy = latest.get("deduct_nrnp_yoy", float("nan"))
    dnrnp_growing = bool(pd.notna(dnrnp_yoy) and dnrnp_yoy > 0)

    ocf_ratio = latest.get("ocf_to_net_profit_ratio", float("nan"))
    ocf_healthy = bool(pd.notna(ocf_ratio) and ocf_ratio > 0.8)

    score = int(gm_rising) + int(revenue_growing) + int(dnrnp_growing) + int(ocf_healthy)
    return {
        "gross_margin_rising": gm_rising,
        "revenue_growing": revenue_growing,
        "dnrnp_growing": dnrnp_growing,
        "ocf_healthy": ocf_healthy,
        "gross_margin_delta": _nan_to_none(gm_delta),
        "revenue_yoy": _nan_to_none(revenue_yoy),
        "deduct_nrnp_yoy": _nan_to_none(dnrnp_yoy),
        "ocf_to_net_profit_ratio": _nan_to_none(ocf_ratio),
        "confirmation_score": score,
    }


def _empty_confirmation() -> dict:
    return {
        "gross_margin_rising": False,
        "revenue_growing": False,
        "dnrnp_growing": False,
        "ocf_healthy": False,
        "gross_margin_delta": None,
        "revenue_yoy": None,
        "deduct_nrnp_yoy": None,
        "ocf_to_net_profit_ratio": None,
        "confirmation_score": 0,
    }


def _nan_to_none(value: float) -> float | None:
    return None if value is None or pd.isna(value) else float(value)


def cache_financials(stock_code: str, df: pd.DataFrame, cache_dir: Path) -> Path:
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / f"{stock_code}.csv"
    df.to_csv(target, index=False, encoding="utf-8-sig")
    return target
