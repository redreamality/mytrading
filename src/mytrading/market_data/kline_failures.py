# ABOUTME: 失败股票列表的加载、写入和增删操作，支持文件锁保证并发安全。
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import normalize_cn_equity_code
from mytrading.market_data.provenance import _acquire_file_lock, _release_file_lock


def load_failed_list(path: Path) -> list[str]:
    if not path.exists():
        return []
    out: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        try:
            out.append(normalize_cn_equity_code(s))
        except ValueError:
            continue
    return sorted(set(out))


def write_failed_list(path: Path, codes: Iterable[str]) -> None:
    ensure_dir(path.parent)
    uniq = sorted({normalize_cn_equity_code(c) for c in codes})
    if not uniq:
        if path.exists():
            path.unlink()
        return
    path.write_text("\n".join(uniq) + "\n", encoding="utf-8")


def add_failed(path: Path, codes: Iterable[str]) -> None:
    lock_path = path.with_suffix(".lock")
    _acquire_file_lock(lock_path)
    try:
        existing = set(load_failed_list(path))
        for c in codes:
            existing.add(normalize_cn_equity_code(c))
        write_failed_list(path, sorted(existing))
    finally:
        _release_file_lock(lock_path)


def remove_failed(path: Path, codes: Iterable[str]) -> None:
    lock_path = path.with_suffix(".lock")
    _acquire_file_lock(lock_path)
    try:
        existing = set(load_failed_list(path))
        for c in codes:
            existing.discard(normalize_cn_equity_code(c))
        write_failed_list(path, sorted(existing))
    finally:
        _release_file_lock(lock_path)
