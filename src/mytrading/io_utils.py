"""文件 I/O 工具函数。

提供目录创建、JSON 读写等常用操作的便捷封装。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


def ensure_dir(path: Path) -> Path:
    """确保目录存在，不存在则递归创建。

    Args:
        path: 目标目录路径

    Returns:
        传入的目录路径（便于链式调用）
    """
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path) -> dict[str, Any]:
    """读取 JSON 文件并返回字典。

    Args:
        path: JSON 文件路径

    Returns:
        解析后的字典
    """
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    """原子写入 JSON 文件（先写临时文件再 rename，防止写入中断导致数据损坏）。

    Args:
        path: 目标文件路径
        payload: 可序列化为 JSON 的数据
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
