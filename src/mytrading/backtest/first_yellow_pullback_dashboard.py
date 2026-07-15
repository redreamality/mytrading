from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from mytrading.backtest.first_yellow_pullback_dashboard_cases import (
    enrich_first_yellow_pullback_case,
)
from mytrading.backtest.trade_dashboard import build_trade_cases


FINAL_REPORT_PATTERN_GROUPS = (
    (
        "first_yellow_pullback_yellow2_v1/all/portfolio/reports/"
        "bull550_bear15_white1/*.json",
    ),
    (
        "first_yellow_pullback_bull_interpolation_v1/dev/portfolio/reports/bull550_bear15_white1/*.json",
        "first_yellow_pullback_bull_interpolation_v1/validation/portfolio/reports/bull550_bear15_white1/*.json",
        "first_yellow_pullback_postselection_v1/postselection/portfolio/reports/bull550_bear15_white1/*.json",
    ),
)


def discover_final_first_yellow_pullback_reports(artifacts_root: Path) -> list[Path]:
    for patterns in FINAL_REPORT_PATTERN_GROUPS:
        reports = [path for pattern in patterns for path in artifacts_root.glob(pattern)]
        if reports:
            return sorted(reports, key=lambda path: (path.stem, str(path)))
    return []


def build_first_yellow_pullback_dashboard_payload(
    report_paths: list[Path],
    *,
    data_root: Path,
    adjust: str = "qfq",
    pre_days: int = 60,
    post_days: int = 5,
) -> dict[str, Any]:
    trades, cycle_metadata, windows = _load_reports(report_paths)
    cases = build_trade_cases(
        trades,
        data_root=data_root,
        adjust=adjust,
        pre_days=pre_days,
        post_days=post_days,
    )
    market_cache = {}
    enriched = [
        enrich_first_yellow_pullback_case(
            case,
            metadata=cycle_metadata[_metadata_key(case)],
            data_root=data_root,
            adjust=adjust,
            market_cache=market_cache,
        )
        for case in cases
    ]
    for index, case in enumerate(enriched, start=1):
        case["case"] = index
    return {
        "title": "黄线首回踩全案例关键动作复盘",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "adjust": adjust,
        "total_cases": len(enriched),
        "windows": windows,
        "source_reports": [str(path) for path in report_paths],
        "cases": enriched,
    }


def generate_first_yellow_pullback_dashboard(
    *,
    report_paths: list[Path],
    data_root: Path,
    output_path: Path,
    adjust: str = "qfq",
    pre_days: int = 60,
    post_days: int = 5,
) -> Path:
    payload = build_first_yellow_pullback_dashboard_payload(
        report_paths,
        data_root=data_root,
        adjust=adjust,
        pre_days=pre_days,
        post_days=post_days,
    )
    template = Path(__file__).with_name("first_yellow_pullback_dashboard_template.html")
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(template.read_text(encoding="utf-8").replace("__DASHBOARD__", data), encoding="utf-8")
    return output_path


def _load_reports(report_paths: list[Path]):
    trades: list[dict[str, Any]] = []
    cycle_metadata: dict[tuple[str, str], dict[str, Any]] = {}
    windows: list[dict[str, Any]] = []
    seen_slices: set[tuple[Any, ...]] = set()
    for report_path in report_paths:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        metadata = report.get("metadata", {})
        window = report_path.stem
        report_trades = report.get("trades", [])
        windows.append(
            {
                "window": window,
                "regime": metadata.get("regime", ""),
                "trade_slices": len(report_trades),
                "source_report": str(report_path),
            }
        )
        for trade in report_trades:
            cycle_key = _cycle_key(trade)
            cycle_metadata.setdefault(
                _metadata_key(trade),
                {
                    "window": window,
                    "regime": metadata.get("regime", ""),
                    "profile": metadata.get("profile", ""),
                    "params": metadata.get("params", {}),
                    "source_report": str(report_path),
                },
            )
            slice_key = (*cycle_key, trade.get("sell_date"), trade.get("shares"), trade.get("sell_price"))
            if slice_key not in seen_slices:
                seen_slices.add(slice_key)
                trades.append(trade)
    return trades, cycle_metadata, windows


def _cycle_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (
        str(row.get("code", "")),
        str(row.get("buy_date", "")),
        f"{float(row.get('buy_price', 0)):.4f}",
    )


def _metadata_key(row: dict[str, Any]) -> tuple[str, str]:
    return str(row.get("code", "")), str(row.get("buy_date", ""))
