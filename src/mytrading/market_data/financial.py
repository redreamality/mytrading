"""Financial data fetching using mootdx Affair class.

Fetches quarterly financial reports (gpcwYYYYMMDD.zip) containing:
- Share capital: total shares, circulating A shares
- Income statement: revenue, net profit
- Balance sheet: total assets, total liabilities, net assets (equity)
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths, normalize_cn_equity_code, normalize_report_date
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


FinancialSource = Literal["cache", "mootdx"]

# Key columns from mootdx financial data (Chinese names from columns.py)
FINANCIAL_COLUMNS_MAP = {
    # Share capital
    "总股本": "total_shares",
    "已上市流通A股": "float_a_shares",
    # Income statement
    "其中：营业收入": "revenue",
    "五、净利润": "net_profit",
    "归属于母公司所有者的净利润": "net_profit_parent",
    # Balance sheet
    "资产总计": "total_assets",
    "负债合计": "total_liabilities",
    "所有者权益（或股东权益）合计": "net_assets",
    # Per share metrics (for reference)
    "每股净资产": "nav_per_share",
    "基本每股收益": "eps",
}

# Standard output columns
FINANCIAL_OUTPUT_COLUMNS = [
    "code",
    "report_date",
    "total_shares",
    "float_a_shares",
    "revenue",
    "net_profit",
    "net_profit_parent",
    "total_assets",
    "total_liabilities",
    "net_assets",
    "nav_per_share",
    "eps",
]


def _parse_report_date_int(report_date_int: int) -> str:
    """Convert report_date integer (e.g., 20240930) to string."""
    return str(int(report_date_int))


def _read_financial_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig", dtype={"code": str})


def _write_financial_csv(path: Path, df: pd.DataFrame) -> None:
    ensure_dir(path.parent)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def list_available_reports() -> list[dict]:
    """List available financial report files from mootdx server.

    Returns list of dicts with keys: filename, filesize, hash
    """
    from mootdx.affair import Affair
    return Affair.files()


def get_latest_report_date() -> str | None:
    """Get the latest available report date (YYYYMMDD format).

    Only returns report dates that are in the past (already released).
    Skips placeholder files that have minimal data (< 100 rows).
    """
    import datetime as dt

    files = list_available_reports()
    if not files:
        return None

    today = dt.date.today()

    # Files are named like gpcw20240930.zip
    # Also filter by filesize - real reports are > 1MB, placeholders are tiny
    dates = []
    for f in files:
        name = f.get("filename", "")
        filesize = f.get("filesize", 0)
        if name.startswith("gpcw") and name.endswith(".zip"):
            date_part = name[4:12]
            if len(date_part) == 8 and date_part.isdigit():
                # Only include dates that are in the past
                try:
                    report_date = dt.datetime.strptime(date_part, "%Y%m%d").date()
                    # Skip future dates and tiny placeholder files (< 10KB)
                    if report_date <= today and filesize > 10000:
                        dates.append(date_part)
                except ValueError:
                    continue
    if not dates:
        return None
    return max(dates)


def fetch_financial_report(
    *,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    report_date: str,
    force_refresh: bool = False,
) -> tuple[pd.DataFrame, FinancialSource]:
    """Fetch and parse a quarterly financial report.

    Args:
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        report_date: Report date in YYYYMMDD format (e.g., "20240930")
        force_refresh: If True, re-download even if cached

    Returns:
        Tuple of (DataFrame with financial data, source)
    """
    report_date = normalize_report_date(report_date)
    cache_path = paths.financial_report_path(report_date=report_date)

    # Check cache
    if cache_path.exists() and not force_refresh:
        df = _read_financial_csv(cache_path)
        if not df.empty:
            return df, "cache"

    # Fetch from mootdx
    from mootdx.affair import Affair

    filename = f"gpcw{report_date}.zip"
    download_dir = str(paths.financial_download_dir)
    ensure_dir(paths.financial_download_dir)

    # Download the file
    Affair.fetch(downdir=download_dir, filename=filename)

    # Parse the file
    raw_df = Affair.parse(downdir=download_dir, filename=filename)

    if raw_df is None or raw_df.empty:
        raise ValueError(f"Failed to parse financial report: {filename}")

    # Reset index to get 'code' as a column
    raw_df = raw_df.reset_index()

    # Select and rename columns
    result_data = {"code": raw_df["code"].astype(str).str.zfill(6)}

    # Extract report_date from the data
    if "report_date" in raw_df.columns:
        result_data["report_date"] = raw_df["report_date"].apply(_parse_report_date_int)
    else:
        result_data["report_date"] = report_date

    # Map Chinese columns to English names
    # Note: mootdx data may have duplicate column names, which returns a DataFrame
    # instead of a Series when accessed. We take the first column in such cases.
    for cn_name, en_name in FINANCIAL_COLUMNS_MAP.items():
        if cn_name in raw_df.columns:
            col_data = raw_df[cn_name]
            # Handle duplicate columns (returns DataFrame instead of Series)
            if isinstance(col_data, pd.DataFrame):
                col_data = col_data.iloc[:, 0]
            result_data[en_name] = pd.to_numeric(col_data, errors="coerce")
        else:
            result_data[en_name] = None

    df = pd.DataFrame(result_data)

    # Ensure all output columns exist
    for col in FINANCIAL_OUTPUT_COLUMNS:
        if col not in df.columns:
            df[col] = None

    df = df[FINANCIAL_OUTPUT_COLUMNS]

    # Save to cache
    _write_financial_csv(cache_path, df)

    # Record provenance
    prov.record(
        f"financial/{report_date}",
        {
            "source": "mootdx",
            "fetched_at_utc": utc_now_iso(),
            "report_date": report_date,
            "rows": int(len(df)),
            "filename": filename,
        },
    )

    return df, "mootdx"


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

    # Parse as_of_date
    if as_of_date is None or as_of_date.lower() == "today":
        cutoff = dt.date.today()
    else:
        as_of_date = as_of_date.replace("-", "")
        cutoff = dt.datetime.strptime(as_of_date, "%Y%m%d").date()

    # Find available cached reports
    financial_dir = paths.financial_dir
    if not financial_dir.exists():
        return None

    available_reports = []
    for f in financial_dir.glob("gpcw*.csv"):
        date_part = f.stem[4:]  # Remove "gpcw" prefix
        if len(date_part) == 8 and date_part.isdigit():
            report_date = dt.datetime.strptime(date_part, "%Y%m%d").date()
            if report_date <= cutoff:
                available_reports.append((report_date, f))

    if not available_reports:
        return None

    # Sort by date descending and find the stock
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

    Args:
        price: Current stock price
        financial: FinancialMetrics instance

    Returns:
        Dict with computed metrics: market_cap, pe, pb, ps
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

    # Market cap = price * total_shares
    if financial.total_shares and financial.total_shares > 0:
        # total_shares is in units of 10000 (万股) in mootdx data
        market_cap = price * financial.total_shares * 10000
        result["market_cap"] = market_cap

        # PE = market_cap / net_profit
        if financial.net_profit and financial.net_profit != 0:
            # net_profit is in units of 10000 (万元) in mootdx data
            result["pe"] = market_cap / (financial.net_profit * 10000)

        # PB = market_cap / net_assets
        if financial.net_assets and financial.net_assets > 0:
            result["pb"] = market_cap / (financial.net_assets * 10000)

        # PS = market_cap / revenue
        if financial.revenue and financial.revenue > 0:
            result["ps"] = market_cap / (financial.revenue * 10000)

    return result
