from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


DATA_ROOT_ENV = "MYTRADING_DATA_ROOT"


def default_data_root() -> Path:
    v = os.environ.get(DATA_ROOT_ENV, "").strip()
    return Path(v) if v else Path("data")


def normalize_cn_equity_code(code: str) -> str:
    code = str(code).strip()
    if not code:
        raise ValueError("code is empty")
    if not code.isdigit():
        raise ValueError(f"code must be digits: {code!r}")
    if len(code) > 6:
        raise ValueError(f"code must be 6 digits: {code!r}")
    return code.zfill(6)


def normalize_adjust(adjust: str) -> str:
    adjust = str(adjust).strip().lower()
    if adjust in {"qfq", "hfq", "none"}:
        return adjust
    raise ValueError("adjust must be one of: qfq, hfq, none")


def normalize_index_code(code: str) -> str:
    """Normalize index code like sh000001, sz399001."""
    code = str(code).strip().lower()
    if not code:
        raise ValueError("index code is empty")
    if code.startswith("sh") or code.startswith("sz"):
        suffix = code[2:]
        if not suffix.isdigit() or len(suffix) != 6:
            raise ValueError(f"index code suffix must be 6 digits: {code!r}")
        return code
    if code.isdigit() and len(code) == 6:
        if code.startswith("0") or code.startswith("8"):
            return f"sh{code}"
        elif code.startswith("3") or code.startswith("9"):
            return f"sz{code}"
        raise ValueError(f"cannot infer market for index code: {code!r}")
    raise ValueError(f"invalid index code format: {code!r}")


def normalize_report_date(report_date: str) -> str:
    """Normalize report date to YYYYMMDD format (quarter end dates)."""
    report_date = str(report_date).strip()
    if len(report_date) == 8 and report_date.isdigit():
        return report_date
    raise ValueError("report_date must be YYYYMMDD format (e.g., 20240930)")


@dataclass(frozen=True)
class MarketDataPaths:
    data_root: Path

    # -------------------- kline (day) -------------------- #
    @property
    def kline_day_dir(self) -> Path:
        return self.data_root / "kline" / "cn-equity" / "day"

    def kline_day_path(self, *, code: str, adjust: str) -> Path:
        code = normalize_cn_equity_code(code)
        adjust = normalize_adjust(adjust)
        return self.kline_day_dir / adjust / f"{code}.csv"

    # -------------------- kline (week) -------------------- #
    @property
    def kline_week_dir(self) -> Path:
        return self.data_root / "kline" / "cn-equity" / "week"

    def kline_week_path(self, *, code: str, adjust: str) -> Path:
        code = normalize_cn_equity_code(code)
        adjust = normalize_adjust(adjust)
        return self.kline_week_dir / adjust / f"{code}.csv"

    # -------------------- corporate actions / adjustment factors -------------------- #
    @property
    def corporate_action_dir(self) -> Path:
        return self.data_root / "corporate_actions" / "cn-equity"

    def xdxr_path(self, *, code: str) -> Path:
        code = normalize_cn_equity_code(code)
        return self.corporate_action_dir / "xdxr" / f"{code}.csv"

    @property
    def adjustment_factor_dir(self) -> Path:
        return self.data_root / "kline" / "cn-equity" / "adjustment_factors"

    def adjustment_factor_path(self, *, code: str) -> Path:
        code = normalize_cn_equity_code(code)
        return self.adjustment_factor_dir / f"{code}.csv"

    # -------------------- mktcap -------------------- #
    @property
    def mktcap_dir(self) -> Path:
        return self.data_root / "snapshots" / "cn-equity" / "mktcap"

    def mktcap_snapshot_path(self, *, yyyymmdd: str) -> Path:
        yyyymmdd = str(yyyymmdd).strip()
        if not (len(yyyymmdd) == 8 and yyyymmdd.isdigit()):
            raise ValueError("yyyymmdd must be YYYYMMDD")
        return self.mktcap_dir / f"mktcap_{yyyymmdd}.csv"

    # -------------------- active market value -------------------- #
    @property
    def active_market_value_dir(self) -> Path:
        return self.data_root / "active_market_value"

    @property
    def active_market_value_daily_path(self) -> Path:
        return self.active_market_value_dir / "0amv_daily.csv"

    @property
    def active_market_value_metadata_path(self) -> Path:
        return self.active_market_value_dir / "0amv_daily.metadata.json"

    @property
    def active_market_value_state_path(self) -> Path:
        return self.active_market_value_dir / "0amv_regime_state.json"

    # -------------------- index -------------------- #
    @property
    def index_dir(self) -> Path:
        return self.data_root / "index"

    def index_path(self, *, code: str) -> Path:
        code = normalize_index_code(code)
        return self.index_dir / f"{code}.csv"

    # -------------------- financial -------------------- #
    @property
    def financial_dir(self) -> Path:
        return self.data_root / "financial"

    def financial_report_path(self, *, report_date: str) -> Path:
        report_date = normalize_report_date(report_date)
        return self.financial_dir / f"gpcw{report_date}.csv"

    @property
    def financial_download_dir(self) -> Path:
        return self.financial_dir / "raw"

    @property
    def financial_quarterly_dir(self) -> Path:
        return self.data_root / "financial_quarterly" / "cn-equity"

    def financial_quarterly_path(self, *, code: str) -> Path:
        code = normalize_cn_equity_code(code)
        return self.financial_quarterly_dir / f"{code}.csv"

    @property
    def financial_quarterly_failures_path(self) -> Path:
        return self.financial_quarterly_dir / "_failures.csv"

    # -------------------- sector -------------------- #
    @property
    def sector_dir(self) -> Path:
        return self.data_root / "sector"

    @property
    def industry_list_path(self) -> Path:
        return self.sector_dir / "industry_list.csv"

    @property
    def concept_list_path(self) -> Path:
        return self.sector_dir / "concept_list.csv"

    @property
    def sector_constituents_dir(self) -> Path:
        return self.sector_dir / "constituents"

    def industry_constituents_path(self, *, industry_code: str) -> Path:
        return self.sector_constituents_dir / "industry" / f"{industry_code}.csv"

    def concept_constituents_path(self, *, concept_code: str) -> Path:
        return self.sector_constituents_dir / "concept" / f"{concept_code}.csv"

    # -------------------- meta -------------------- #
    @property
    def meta_dir(self) -> Path:
        return self.data_root / "meta"

    @property
    def provenance_path(self) -> Path:
        return self.meta_dir / "provenance.json"

    @property
    def failed_stocks_path(self) -> Path:
        return self.meta_dir / "failed_stocks.txt"
