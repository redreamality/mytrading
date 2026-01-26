from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mytrading.io_utils import read_json, write_json


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class ProvenanceStore:
    path: Path

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _read_all(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        v = read_json(self.path)
        return v if isinstance(v, dict) else {}

    def record(self, key: str, payload: dict[str, Any]) -> None:
        data = self._read_all()
        payload = dict(payload)
        payload.setdefault("updated_at_utc", utc_now_iso())
        data[key] = payload
        write_json(self.path, data)

    def get(self, key: str) -> dict[str, Any] | None:
        data = self._read_all()
        v = data.get(key)
        return v if isinstance(v, dict) else None

