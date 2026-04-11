"""Financial report fetching via mootdx Affair (gpcwYYYYMMDD.zip)."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Literal

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.csv_io import read_csv, write_csv
from mytrading.market_data.paths import MarketDataPaths, normalize_report_date
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


FinancialSource = Literal["cache", "mootdx"]

# Key columns from mootdx financial data (Chinese names from columns.py)
FINANCIAL_COLUMNS_MAP = {
    "总股本": "total_shares",
    "已上市流通A股": "float_a_shares",
    "其中：营业收入": "revenue",
    "五、净利润": "net_profit",
    "归属于母公司所有者的净利润": "net_profit_parent",
    "资产总计": "total_assets",
    "负债合计": "total_liabilities",
    "所有者权益（或股东权益）合计": "net_assets",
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
    return read_csv(path, dtype={"code": str})


def _write_financial_csv(path: Path, df: pd.DataFrame) -> None:
    write_csv(path, df)


def list_available_reports() -> list[dict]:
    """List available financial report files from mootdx server."""
    from mootdx.affair import Affair
    return Affair.files()


def get_latest_report_date() -> str | None:
    """Get the latest available report date (YYYYMMDD). Skips future/placeholder files."""
    import datetime as dt

    files = list_available_reports()
    if not files:
        return None

    today = dt.date.today()

    dates = []
    for f in files:
        name = f.get("filename", "")
        filesize = f.get("filesize", 0)
        if name.startswith("gpcw") and name.endswith(".zip"):
            date_part = name[4:12]
            if len(date_part) == 8 and date_part.isdigit():
                try:
                    report_date = dt.datetime.strptime(date_part, "%Y%m%d").date()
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
    """Fetch and parse a quarterly financial report from mootdx."""
    report_date = normalize_report_date(report_date)
    cache_path = paths.financial_report_path(report_date=report_date)

    if cache_path.exists() and not force_refresh:
        df = _read_financial_csv(cache_path)
        if not df.empty:
            return df, "cache"

    from mootdx.affair import Affair

    filename = f"gpcw{report_date}.zip"
    download_dir = str(paths.financial_download_dir)
    ensure_dir(paths.financial_download_dir)

    Affair.fetch(downdir=download_dir, filename=filename)
    raw_df = Affair.parse(downdir=download_dir, filename=filename)

    if raw_df is None or raw_df.empty:
        raise ValueError(f"Failed to parse financial report: {filename}")

    raw_df = raw_df.reset_index()
    result_data = {"code": raw_df["code"].astype(str).str.zfill(6)}

    if "report_date" in raw_df.columns:
        result_data["report_date"] = raw_df["report_date"].apply(_parse_report_date_int)
    else:
        result_data["report_date"] = report_date

    # mootdx may return duplicate column names → DataFrame instead of Series
    for cn_name, en_name in FINANCIAL_COLUMNS_MAP.items():
        if cn_name in raw_df.columns:
            col_data = raw_df[cn_name]
            if isinstance(col_data, pd.DataFrame):
                col_data = col_data.iloc[:, 0]
            result_data[en_name] = pd.to_numeric(col_data, errors="coerce")
        else:
            result_data[en_name] = None

    df = pd.DataFrame(result_data)

    for col in FINANCIAL_OUTPUT_COLUMNS:
        if col not in df.columns:
            df[col] = None

    df = df[FINANCIAL_OUTPUT_COLUMNS]

    _write_financial_csv(cache_path, df)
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
