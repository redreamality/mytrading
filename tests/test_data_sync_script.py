from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_daily_ops_script_includes_active_market_value(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "scripts/ops/run_data_sync.py",
            "--tasks",
            "daily",
            "--dry-run",
            "--sequential",
            "--data-root",
            str(tmp_path / "data"),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    assert "active_market_value" in result.stdout
