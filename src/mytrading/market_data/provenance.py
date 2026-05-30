"""数据来源追踪存储。

记录每次数据获取的元信息（来源、时间、参数等），用于审计和调试。
采用跨进程安全的文件锁 + 原子写入。
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mytrading.io_utils import read_json, write_json

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    """返回当前 UTC 时间的 ISO 8601 格式字符串（精确到秒）。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _acquire_file_lock(lock_path: Path, timeout: float = 300.0) -> None:
    """获取基于文件的跨进程锁。

    简单自旋锁：创建 .lock 文件表示占用，删除表示释放。
    利用 open(x, 'x') 的原子性保证互斥。
    """
    deadline = time.monotonic() + timeout
    while True:
        try:
            lock_path.open("x").close()
            return
        except FileExistsError:
            if time.monotonic() > deadline:
                try:
                    stale_seconds = time.time() - lock_path.stat().st_mtime
                except FileNotFoundError:
                    continue
                if stale_seconds > timeout:
                    logger.warning("Removing stale lock: %s", lock_path)
                    lock_path.unlink(missing_ok=True)
                    deadline = time.monotonic() + timeout
                    continue
                raise TimeoutError(f"Timed out waiting for lock: {lock_path}")
            time.sleep(0.05)


def _release_file_lock(lock_path: Path) -> None:
    """释放文件锁。"""
    lock_path.unlink(missing_ok=True)


@dataclass(frozen=True)
class ProvenanceStore:
    """数据来源追踪存储。

    以 JSON 文件形式记录每个数据项的获取元信息，支持跨进程安全的并发写入。

    Attributes:
        path: JSON 存储文件路径
    """

    path: Path

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def _lock_path(self) -> Path:
        return self.path.with_suffix(".lock")

    def _read_all(self) -> dict[str, Any]:
        """读取所有追踪记录，对损坏的 JSON 做容错处理。"""
        if not self.path.exists():
            return {}
        try:
            v = read_json(self.path)
            return v if isinstance(v, dict) else {}
        except json.JSONDecodeError as e:
            logger.warning("provenance.json 损坏，尝试恢复: %s", e)
            try:
                content = self.path.read_text(encoding="utf-8")
                decoder = json.JSONDecoder()
                obj, _ = decoder.raw_decode(content)
                if isinstance(obj, dict):
                    # 恢复后立即回写修复
                    write_json(self.path, obj)
                    logger.info("provenance.json 已自动修复，%d 条记录", len(obj))
                    return obj
            except Exception:
                pass
            logger.error("provenance.json 无法恢复，将从空记录重新开始")
            return {}
        except Exception as e:
            logger.error("读取 provenance.json 失败: %s", e)
            return {}

    def record(self, key: str, payload: dict[str, Any]) -> None:
        """记录一条数据来源信息。

        Args:
            key: 数据项标识，如 "kline/cn-equity/day/qfq/000001"
            payload: 元信息字典（source, fetched_at_utc, rows 等）
        """
        _acquire_file_lock(self._lock_path)
        try:
            data = self._read_all()
            payload = dict(payload)
            payload.setdefault("updated_at_utc", utc_now_iso())
            data[key] = payload
            write_json(self.path, data)
        finally:
            _release_file_lock(self._lock_path)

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
