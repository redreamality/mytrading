from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_trigger_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "research" / "index_addition_trigger.py"
    spec = importlib.util.spec_from_file_location("index_addition_trigger", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_index_addition_trigger_matches_configured_date() -> None:
    mod = _load_trigger_module()
    assert mod.should_run("2025-12-15", ["2025-12-15"]) is True
    assert mod.should_run("2025-12-16", ["2025-12-15"]) is False
    assert mod.should_run("2025-12-16", ["2025-12-15"], force=True) is True
