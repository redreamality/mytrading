from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rq1.io_utils import read_json, write_json


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class CachePaths:
    base_dir: Path

    @property
    def index_dir(self) -> Path:
        return self.base_dir / "index"

    @property
    def sw1_dir(self) -> Path:
        return self.base_dir / "industry" / "sw1"

    @property
    def sw1_daily_dir(self) -> Path:
        return self.sw1_dir / "daily"

    @property
    def provenance_path(self) -> Path:
        return self.base_dir / "provenance.json"


class ProvenanceStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._data: dict[str, Any] = {}
        if path.exists():
            self._data = read_json(path)

    def record(self, key: str, payload: dict[str, Any]) -> None:
        payload = dict(payload)
        payload.setdefault("updated_at_utc", utc_now_iso())
        self._data[key] = payload
        write_json(self._path, self._data)

    def get(self, key: str) -> dict[str, Any] | None:
        v = self._data.get(key)
        if isinstance(v, dict):
            return v
        return None

