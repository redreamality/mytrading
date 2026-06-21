from __future__ import annotations

import csv
import importlib.util
import json
import re
from pathlib import Path


def test_render_big_bullish_blend_dashboard_writes_interactive_html(tmp_path: Path, monkeypatch) -> None:
    module = _load_renderer()
    out_dir = tmp_path / "blend"
    out_dir.mkdir()
    _write_summary(out_dir / "summary.csv")
    _write_curves(out_dir / "equity_curves.csv")
    monkeypatch.setattr(module, "OUT_DIR", out_dir)

    assert module.main() == 0

    html = (out_dir / "dashboard.html").read_text(encoding="utf-8")
    payload = _extract_payload(html)
    assert '<select id="blend">' in html
    assert '<select id="window">' in html
    assert '<canvas id="chart"' in html
    assert "stable50_right30_def20" in html
    assert payload["summary"][0]["blend"] == "stable50_right30_def20"
    assert payload["curves"]["stable50_right30_def20"]["2024"][1]["drawdown"] == 0.02


def _load_renderer():
    path = Path(__file__).resolve().parents[1] / "scripts/research/render_big_bullish_blend_dashboard.py"
    spec = importlib.util.spec_from_file_location("render_big_bullish_blend_dashboard", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_summary(path: Path) -> None:
    rows = [
        {
            "blend": "stable50_right30_def20",
            "window": "2024",
            "weights": '{"stable_default": 0.5}',
            "total_return": "0.08",
            "max_drawdown": "0.09",
            "sharpe_ratio": "0.5",
            "total_trades": "10",
            "final_equity": "108000",
        },
        {
            "blend": "stable_100",
            "window": "2024",
            "weights": '{"stable_default": 1.0}',
            "total_return": "0.04",
            "max_drawdown": "0.07",
            "sharpe_ratio": "0.1",
            "total_trades": "8",
            "final_equity": "104000",
        },
    ]
    _write_csv(path, rows)


def _write_curves(path: Path) -> None:
    rows = []
    for blend in ["stable50_right30_def20", "stable_100"]:
        rows.extend([
            {"blend": blend, "window": "2024", "date": "2024-01-01", "point": "start", "equity_norm": "1.0", "equity": "100000", "drawdown": "0.0"},
            {"blend": blend, "window": "2024", "date": "2024-01-02", "point": "daily", "equity_norm": "1.02", "equity": "102000", "drawdown": "0.02"},
        ])
    _write_csv(path, rows)


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _extract_payload(html: str) -> dict:
    match = re.search(r"const DATA=(.*?);\nconst pct=", html, re.S)
    assert match
    return json.loads(match.group(1))
