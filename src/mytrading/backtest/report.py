"""回测报告生成模块"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from mytrading.backtest.metrics import BacktestMetrics
from mytrading.backtest.report_html import generate_html_report


def generate_json_report(
    metrics: BacktestMetrics,
    strategy_name: str,
    start_date: str,
    end_date: str,
    trades: list[dict[str, Any]],
    output_path: Path,
    equity_curve: list[tuple[str, float]] | None = None,
    metadata: dict[str, Any] | None = None,
) -> Path:
    """生成 JSON 格式的回测报告。"""
    report = {
        "generated_at": datetime.now().isoformat(),
        "strategy": strategy_name,
        "period": {
            "start": start_date,
            "end": end_date,
        },
        "metrics": asdict(metrics),
        "trades": trades,
        "equity_curve": [
            {"date": str(d), "equity": float(e)} for d, e in (equity_curve or [])
        ],
        "metadata": metadata or {},
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    return output_path


__all__ = ["generate_json_report", "generate_html_report"]
