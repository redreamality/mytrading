from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


DEFAULT_CACHE_DIR = Path("research/rq2/cache")
DEFAULT_OUTPUT_DIR = Path("research/rq2/output")
DEFAULT_SMOKE_OUTPUT_DIR = Path("research/rq2/output-smoke")

PRICE_HIKE_TABLE_PATH = Path("data/announcements/cn-equity/price_hike/all.csv")


@dataclass(frozen=True)
class RQ2CachePaths:
    base_dir: Path

    @property
    def announcements_dir(self) -> Path:
        return self.base_dir / "announcements"

    @property
    def financials_dir(self) -> Path:
        return self.base_dir / "financials"

    @property
    def provenance_path(self) -> Path:
        return self.base_dir / "provenance.json"
