"""Financial data querying and valuation computation.

Provides functions to look up cached financial reports and compute
valuation metrics (PE, PB, PS) from price + financial data.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

from mytrading.market_data.financial import _read_financial_csv
from mytrading.market_data.paths import MarketDataPaths, normalize_cn_equity_code


def get_latest_financial(
    *,
    code: str,
    paths: MarketDataPaths,
    as_of_date: str | None = None,
) -> dict | None:
    """Get the latest financial data for a specific stock.

    Args:
        code: Stock code (6 digits)
        paths: MarketDataPaths instance
        as_of_date: Optional cutoff date (YYYYMMDD or YYYY-MM-DD).
                    Returns latest report available as of this date.

    Returns:
        Dict with financial metrics or None if not found
    """
    code = normalize_cn_equity_code(code)

    if as_of_date is None or as_of_date.lower() == "today":
        cutoff = dt.date.today()
    else:
        as_of_date = as_of_date.replace("-", "")
        cutoff = dt.datetime.strptime(as_of_date, "%Y%m%d").date()

    financial_dir = paths.financial_dir
    if not financial_dir.exists():
        return None

    available_reports = []
    for f in financial_dir.glob("gpcw*.csv"):
        date_part = f.stem[4:]
        if len(date_part) == 8 and date_part.isdigit():
            report_date = dt.datetime.strptime(date_part, "%Y%m%d").date()
            if report_date <= cutoff:
                available_reports.append((report_date, f))

    if not available_reports:
        return None

    available_reports.sort(key=lambda x: x[0], reverse=True)

    for report_date, report_path in available_reports:
        df = _read_financial_csv(report_path)
        df["code"] = df["code"].astype(str).str.zfill(6)
        row = df[df["code"] == code]
        if not row.empty:
            result = row.iloc[0].to_dict()
            result["_report_file_date"] = report_date.strftime("%Y%m%d")
            return result

    return None


@dataclass(frozen=True)
class FinancialMetrics:
    """Computed financial metrics for a stock."""
    code: str
    report_date: str
    total_shares: float | None
    float_a_shares: float | None
    revenue: float | None
    net_profit: float | None
    net_profit_parent: float | None
    total_assets: float | None
    total_liabilities: float | None
    net_assets: float | None

    @classmethod
    def from_dict(cls, d: dict) -> "FinancialMetrics":
        return cls(
            code=str(d.get("code", "")),
            report_date=str(d.get("report_date", "")),
            total_shares=d.get("total_shares"),
            float_a_shares=d.get("float_a_shares"),
            revenue=d.get("revenue"),
            net_profit=d.get("net_profit"),
            net_profit_parent=d.get("net_profit_parent"),
            total_assets=d.get("total_assets"),
            total_liabilities=d.get("total_liabilities"),
            net_assets=d.get("net_assets"),
        )


def compute_valuation(
    *,
    price: float,
    financial: FinancialMetrics,
) -> dict:
    """Compute valuation metrics from price and financial data.

    Returns dict with: market_cap, pe, pb, ps
    """
    result = {
        "price": price,
        "code": financial.code,
        "report_date": financial.report_date,
        "market_cap": None,
        "pe": None,
        "pb": None,
        "ps": None,
    }

    if financial.total_shares and financial.total_shares > 0:
        # total_shares is in units of 万股 in mootdx data
        market_cap = price * financial.total_shares * 10000
        result["market_cap"] = market_cap

        if financial.net_profit and financial.net_profit != 0:
            result["pe"] = market_cap / (financial.net_profit * 10000)

        if financial.net_assets and financial.net_assets > 0:
            result["pb"] = market_cap / (financial.net_assets * 10000)

        if financial.revenue and financial.revenue > 0:
            result["ps"] = market_cap / (financial.revenue * 10000)

    return result
