from __future__ import annotations

import csv
import importlib.util
import json
import re
from pathlib import Path


def test_all_cases_dashboard_writes_paged_data(tmp_path: Path) -> None:
    module = _load_module()
    data_root = _write_kline_data(tmp_path)
    detail = tmp_path / "detail.csv"
    _write_detail(detail)
    out_dir = tmp_path / "out"

    result = module.render_dashboard(
        detail,
        data_root,
        out_dir,
        "hfq",
        2,
        "2016-01-01",
        "cond_amount_ge5_combo",
    )

    html = (out_dir / "dashboard.html").read_text(encoding="utf-8")
    manifest = _extract_manifest(html)
    assert result["cases"] == 3
    assert manifest["pages"] == 2
    assert manifest["counts"]["qboost_q2_boosted"] == 1
    assert manifest["actual_start"] == "2020-01-02"
    assert "fetch(" not in html
    assert '"bars"' not in html
    assert (out_dir / "case_index.csv").exists()
    assert "000001" in (out_dir / "pages" / "page_001.js").read_text(encoding="utf-8")
    assert "000003" in (out_dir / "pages" / "page_002.js").read_text(encoding="utf-8")


def _load_module():
    path = Path("scripts/research/render_keyk_optimization_all_cases_dashboard.py").resolve()
    spec = importlib.util.spec_from_file_location("render_keyk_optimization_all_cases_dashboard", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_detail(path: Path) -> None:
    rows = [
        _row("000001", "addon", "2020-01-02", "2020-01-03", 10.2, 2, 0.08),
        _row("000002", "tail", "2020-01-03", "2020-01-06", 10.4, 1, 0.10),
        _row("000003", "big_bullish_defensive", "2020-01-06", "2020-01-07", 10.6, 1, 0.075),
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _row(code: str, source: str, signal: str, buy: str, price: float, raw: int, weight: float) -> dict:
    return {
        "variant": "cond_amount_ge5_combo",
        "source": source,
        "code": code,
        "buy_signal_date": signal,
        "buy_date": buy,
        "buy_price": price,
        "score": 20.0,
        "raw_count": raw,
        "volume_ratio20": 5.5,
        "amount_billion": 1.2,
        "turnover_rate": 2.0,
        "sh000905_ret60": 0.03,
        "default_weight": weight,
    }


def _write_kline_data(tmp_path: Path) -> Path:
    root = tmp_path / "data" / "kline" / "cn-equity" / "day" / "hfq"
    root.mkdir(parents=True)
    for code in ("000001", "000002", "000003"):
        rows = ["date,open,high,low,close,volume"]
        for i, day in enumerate(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07", "2020-01-08"]):
            price = 10 + i * 0.2
            rows.append(f"{day},{price},{price + 0.5},{price - 0.2},{price + 0.1},{1000 + i}")
        (root / f"{code}.csv").write_text("\n".join(rows), encoding="utf-8-sig")
    return tmp_path / "data"


def _extract_manifest(html: str) -> dict:
    match = re.search(r"const MANIFEST=(.*?);\nconst \$=", html, re.S)
    assert match
    return json.loads(match.group(1))
