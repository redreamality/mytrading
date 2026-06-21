from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_module():
    path = Path("scripts/research/analyze_keyk_tail_exit_payoff_capture.py").resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_forward_map_skips_incomplete_forward_rows(tmp_path: Path) -> None:
    module = _load_module()
    path = tmp_path / "detail.csv"
    path.write_text(
        "variant,code,signal_date,max_gain_60d,max_gain_120d,days_to_max_120d\n"
        "latest_scorebin_all,000001,2024-01-01,0.1,,\n"
        "latest_scorebin_all,000002,2024-01-02,0.2,0.3,12\n",
        encoding="utf-8",
    )

    forward = module._forward_map(path)

    assert ("000001", "2024-01-01") not in forward
    assert forward[("000002", "2024-01-02")]["max_gain_120d"] == 0.3
