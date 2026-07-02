"""
回测报告生成测试
"""
from __future__ import annotations

import json
from pathlib import Path

from mytrading.backtest import (
    BacktestMetrics,
    generate_json_report,
    generate_html_report,
)


class TestReportGeneration:
    def test_generate_json_report(self, tmp_path: Path):
        metrics = BacktestMetrics(
            total_return=0.1,
            annualized_return=0.4,
            win_rate=0.6,
            max_drawdown=0.05,
            sharpe_ratio=1.5,
            profit_factor=2.0,
            total_trades=10,
            winning_trades=6,
            losing_trades=4,
            avg_return_per_trade=0.02,
            avg_holding_days=5.0,
        )
        output_path = tmp_path / "report.json"
        generate_json_report(
            metrics=metrics,
            strategy_name="test",
            start_date="2024-01-01",
            end_date="2024-03-01",
            trades=[],
            output_path=output_path,
            metadata={"red_layer_gate": {"filtered_count": 2}},
        )
        assert output_path.exists()

        with open(output_path) as f:
            data = json.load(f)
        assert data["strategy"] == "test"
        assert data["metrics"]["total_return"] == 0.1
        assert data["metadata"]["red_layer_gate"]["filtered_count"] == 2

    def test_generate_html_report(self, tmp_path: Path):
        metrics = BacktestMetrics(
            total_return=0.1,
            annualized_return=0.4,
            win_rate=0.6,
            max_drawdown=0.05,
            sharpe_ratio=1.5,
            profit_factor=2.0,
            total_trades=10,
            winning_trades=6,
            losing_trades=4,
            avg_return_per_trade=0.02,
            avg_holding_days=5.0,
        )
        output_path = tmp_path / "report.html"
        generate_html_report(
            metrics=metrics,
            strategy_name="test",
            start_date="2024-01-01",
            end_date="2024-03-01",
            trades=[],
            equity_curve=[("2024-01-01", 100_000), ("2024-02-01", 105_000)],
            output_path=output_path,
        )
        assert output_path.exists()

        content = output_path.read_text()
        assert "test" in content
