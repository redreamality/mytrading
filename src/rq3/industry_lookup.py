"""行业映射: 优先复用 rq2 已缓存的 sector_index.json, 缺失降级 '未知'。

不在线拉取(全市场批量时东财 push2 RemoteDisconnected), 纯本地查表。
"""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_SECTOR_INDEX = Path("research/rq2/cache/sector_index.json")


def load_industry_map(path: Path = DEFAULT_SECTOR_INDEX) -> dict[str, str]:
    path = Path(path)
    if not path.exists():
        return {}
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if "__error__" in loaded:
        return {}
    return {str(k).zfill(6): v for k, v in loaded.items()}


def lookup(code: str, mapping: dict[str, str]) -> str:
    return mapping.get(str(code).zfill(6), "未知")
