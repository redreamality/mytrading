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


@dataclass(frozen=True)
class MarketDataPaths:
    data_root: Path

    @property
    def kline_day_dir(self) -> Path:
        return self.data_root / "kline" / "cn-equity" / "day"

    def kline_day_path(self, *, code: str, adjust: str) -> Path:
        code = normalize_cn_equity_code(code)
        adjust = normalize_adjust(adjust)
        return self.kline_day_dir / adjust / f"{code}.csv"

    @property
    def mktcap_dir(self) -> Path:
        return self.data_root / "snapshots" / "cn-equity" / "mktcap"

    def mktcap_snapshot_path(self, *, yyyymmdd: str) -> Path:
        yyyymmdd = str(yyyymmdd).strip()
        if not (len(yyyymmdd) == 8 and yyyymmdd.isdigit()):
            raise ValueError("yyyymmdd must be YYYYMMDD")
        return self.mktcap_dir / f"mktcap_{yyyymmdd}.csv"

    @property
    def meta_dir(self) -> Path:
        return self.data_root / "meta"

    @property
    def provenance_path(self) -> Path:
        return self.meta_dir / "provenance.json"

    @property
    def failed_stocks_path(self) -> Path:
        return self.meta_dir / "failed_stocks.txt"

