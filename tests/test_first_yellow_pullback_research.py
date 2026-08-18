from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from mytrading.backtest.metrics import BacktestMetrics


SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts" / "research"
sys.path.insert(0, str(SCRIPT_DIR))

from first_yellow_pullback_research_profiles import (  # noqa: E402
    profile_params,
    select_profiles,
)
from first_yellow_pullback_research_windows import select_windows  # noqa: E402
from first_yellow_pullback_research_metrics import research_metrics  # noqa: E402
from first_yellow_pullback_research_report import write_research_outputs  # noqa: E402
from compare_first_yellow_pullback_yellow_stop import (  # noqa: E402
    build_window_comparison,
)


def test_first_yellow_pullback_profile_includes_fixed_entry_params() -> None:
    params = profile_params("buy_close_fly8_5_white1")

    assert params["lookback_days"] == 120
    assert params["min_white_above_days"] == 20
    assert params["stop_anchor"] == "buy_bar"
    assert params["fly_trim_ratio"] == 0.5
    assert params["yellow_exit_confirm_days"] == 2


def test_research_profile_and_window_filters_reject_unknown_profiles() -> None:
    assert select_profiles("buy_close_stop_only") == ["buy_close_stop_only"]
    assert [window[0] for window in select_windows("dev", "dev1_2024h1")] == ["dev1_2024h1"]
    assert [window[0] for window in select_windows("all", "")] == [
        "dev1_2024h1",
        "dev2_2024h2_2025h1",
        "holdout_2025h2",
        "audit_bull_2020",
        "audit_bear_2021_2022",
        "audit_bear_2022",
        "audit_mixed_2023",
        "audit_2026ytd",
    ]
    assert [
        window[0]
        for window in select_windows("all", "", include_postselection=True)
    ][-1] == "postselect_2019"

    try:
        select_profiles("missing")
    except ValueError as error:
        assert "missing" in str(error)
    else:
        raise AssertionError("unknown profile must be rejected")


def test_research_report_writes_partial_window_and_exit_outputs(tmp_path: Path) -> None:
    rows = [_window_row()]

    write_research_outputs(
        tmp_path,
        rows,
        run_metadata={
            "stage": "dev",
            "mode": "research",
            "initial_capital": 80000.0,
            "sharpe_basis": "zero_rf_daily",
        },
    )

    payload = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert payload["windows"][0]["profile"] == rows[0]["profile"]
    assert payload["windows"][0]["annualized_return"] is None
    assert payload["profiles"][0]["trades_total"] == 3
    assert "stop_loss" in (tmp_path / "exit_reason_counts.csv").read_text(encoding="utf-8-sig")
    assert "buy_close_fly8_5_white1" in (tmp_path / "README.md").read_text(encoding="utf-8")


def test_research_metrics_keep_engine_sharpe_and_use_zero_risk_free_rate() -> None:
    result = SimpleNamespace(
        metrics=BacktestMetrics(
            total_return=0.03,
            annualized_return=0.08,
            win_rate=0.5,
            max_drawdown=0.02,
            sharpe_ratio=9.0,
            total_trades=2,
            winning_trades=1,
            losing_trades=1,
            avg_return_per_trade=0.01,
            avg_holding_days=3.0,
            profit_factor=1.2,
        ),
        equity_curve=[("d1", 100.0), ("d2", 101.0), ("d3", 100.5)],
    )

    metrics = research_metrics(result, "research")

    assert metrics["engine_sharpe_ratio"] == 9.0
    assert metrics["sharpe_ratio"] != 9.0
    assert not any(isinstance(value, complex) for value in metrics.values())


def test_yellow_stop_comparison_reports_window_metric_deltas() -> None:
    baseline = {
        "windows": [
            {
                "profile": "candidate",
                "window": "dev1",
                "sharpe_ratio": 0.5,
                "total_return": 0.04,
                "max_drawdown": 0.08,
                "total_trades": 10,
            }
        ]
    }
    current = {
        "windows": [
            {
                "profile": "candidate",
                "window": "dev1",
                "regime": "range",
                "sharpe_ratio": 0.8,
                "total_return": 0.06,
                "max_drawdown": 0.07,
                "total_trades": 11,
            }
        ]
    }

    row = build_window_comparison(current, [baseline], "candidate")[0]

    assert row["sharpe_delta"] == 0.3
    assert row["return_delta"] == 0.02
    assert row["drawdown_delta"] == -0.01


def _window_row() -> dict:
    return {
        "profile": "buy_close_fly8_5_white1",
        "window": "dev1_2024h1",
        "start": "2024-01-01",
        "end": "2024-08-31",
        "regime": "range",
        "signal_count": 5,
        "total_return": 0.08,
        "annualized_return": complex(0.12, -0.3),
        "win_rate": 0.67,
        "max_drawdown": 0.05,
        "sharpe_ratio": 1.2,
        "total_trades": 3,
        "winning_trades": 2,
        "losing_trades": 1,
        "avg_return_per_trade": 0.03,
        "avg_holding_days": 8.0,
        "profit_factor": 1.5,
        "params_json": "{}",
        "exit_reasons_json": json.dumps({"stop_loss": 1, "white_exit": 2}),
        "report_path": "report.json",
    }
