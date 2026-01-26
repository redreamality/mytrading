from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths, normalize_adjust, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso
from mytrading.market_data.schema import standardize_kline_df


@dataclass(frozen=True)
class ImportResult:
    imported: int
    skipped: int
    failed: int


def import_stocktradebyz_kline(
    *,
    legacy_dir: Path,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    adjust: str,
    overwrite: bool,
    limit: int | None = None,
) -> ImportResult:
    """
    One-time import: flat <code>.csv (StockTradebyZ/data) -> data_root structured layout.
    """
    legacy_dir = Path(legacy_dir)
    if not legacy_dir.exists():
        raise FileNotFoundError(f"legacy_dir not found: {legacy_dir}")
    if not legacy_dir.is_dir():
        raise NotADirectoryError(f"legacy_dir is not a directory: {legacy_dir}")

    adjust = normalize_adjust(adjust)

    imported = 0
    skipped = 0
    failed = 0

    csv_files = sorted(legacy_dir.glob("*.csv"))
    for p in csv_files:
        stem = p.stem.strip()
        if not (stem.isdigit() and 1 <= len(stem) <= 6):
            continue
        code = normalize_cn_equity_code(stem)

        out_path = paths.kline_day_path(code=code, adjust=adjust)
        if out_path.exists() and not overwrite:
            skipped += 1
            continue

        try:
            raw = pd.read_csv(p)
            df = standardize_kline_df(raw)
            ensure_dir(out_path.parent)
            df.to_csv(out_path, index=False, encoding="utf-8-sig")

            prov.record(
                f"kline/cn-equity/day/{adjust}/{code}",
                {
                    "source": "import:stocktradebyz",
                    "imported_at_utc": utc_now_iso(),
                    "legacy_dir": str(legacy_dir),
                    "legacy_path": str(p),
                    "rows": int(len(df)),
                    "min_date": str(df["date"].min()) if not df.empty else None,
                    "max_date": str(df["date"].max()) if not df.empty else None,
                },
            )
            imported += 1
        except Exception:
            failed += 1

        if limit is not None and (imported + skipped + failed) >= limit:
            break

    prov.record(
        f"imports/stocktradebyz/kline/day/{adjust}",
        {
            "source": "import:stocktradebyz",
            "imported_at_utc": utc_now_iso(),
            "legacy_dir": str(legacy_dir),
            "imported": imported,
            "skipped": skipped,
            "failed": failed,
        },
    )

    return ImportResult(imported=imported, skipped=skipped, failed=failed)

