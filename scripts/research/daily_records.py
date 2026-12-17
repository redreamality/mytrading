from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def shanghai_now():
    return datetime.now(timezone(timedelta(hours=8)))


def stamp_for(target):
    require(date.fromisoformat(target).isoformat() == target, "日期格式应为 YYYY-MM-DD")
    return target.replace("-", "")


def output_dir(target):
    return Path(__file__).resolve().parents[2] / "artifacts/automation/sync" / stamp_for(target)


def dated(path, target):
    obj = json.loads(path.read_text("utf-8"))
    require(obj["target_date"] == target, f"日期不符：{path}")
    return obj


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(text.encode("utf-8"))
    Path(stream.name).replace(path)


def save(path, payload):
    write_text(path, json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))


@contextmanager
def exclusive(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        try:
            import os
            stream.write(f"pid={os.getpid()}\n")
            stream.flush()
            yield
        finally:
            stream.close()
            path.unlink()
