"""数据来源追踪存储。

记录每次数据获取的元信息（来源、时间、参数等），用于审计和调试。
采用线程安全的 JSON 文件存储。
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mytrading.io_utils import read_json, write_json


def utc_now_iso() -> str:
    """返回当前 UTC 时间的 ISO 8601 格式字符串（精确到秒）。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class ProvenanceStore:
    """数据来源追踪存储。

    以 JSON 文件形式记录每个数据项的获取元信息，支持线程安全的并发写入。

    Attributes:
        path: JSON 存储文件路径
    """

    path: Path

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        object.__setattr__(self, "_lock", threading.Lock())

    def _read_all(self) -> dict[str, Any]:
        """读取所有追踪记录。"""
        if not self.path.exists():
            return {}
        v = read_json(self.path)
        return v if isinstance(v, dict) else {}

    def record(self, key: str, payload: dict[str, Any]) -> None:
        """记录一条数据来源信息。

        Args:
            key: 数据项标识，如 "kline/cn-equity/day/qfq/000001"
            payload: 元信息字典（source, fetched_at_utc, rows 等）
        """
        with self._lock:
            data = self._read_all()
            payload = dict(payload)
            payload.setdefault("updated_at_utc", utc_now_iso())
            data[key] = payload
            write_json(self.path, data)

    def get(self, key: str) -> dict[str, Any] | None:
        """获取指定数据项的来源信息。

        Args:
            key: 数据项标识

        Returns:
            元信息字典，不存在时返回 None
        """
        data = self._read_all()
        v = data.get(key)
        return v if isinstance(v, dict) else None

