from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from mytrading import cli_main as mytrading_cli
from rq1 import cli as rq1_cli


def test_rq1_cli_defaults_use_research_workspace() -> None:
    args = rq1_cli._parse_args(["run"])

    assert args.cache_dir == "research/rq1/cache"
    assert args.output_dir == "research/rq1/output"


def test_mytrading_select_defaults_use_artifacts_paths(monkeypatch) -> None:
    captured: dict[str, Path] = {}

    def fake_run_selection(**kwargs):
        captured["output_dir"] = kwargs["output_dir"]
        return [], []

    monkeypatch.setattr(mytrading_cli, "run_selection", fake_run_selection)

    assert mytrading_cli.main(["select"]) == 0
    assert captured["output_dir"] == Path("artifacts/selection")


def test_mytrading_backtest_defaults_use_artifacts_paths(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run_backtest(**kwargs):
        captured.update(kwargs)
        metrics = SimpleNamespace(
            total_return=0.0,
            annualized_return=0.0,
            win_rate=0.0,
            max_drawdown=0.0,
            sharpe_ratio=0.0,
            total_trades=0,
        )
        return SimpleNamespace(
            strategy_name=kwargs["strategy_name"],
            start_date=kwargs["start_date"],
            end_date=kwargs["end_date"],
            metrics=metrics,
        )

    monkeypatch.setattr(mytrading_cli, "run_backtest", fake_run_backtest)

    assert mytrading_cli.main(
        ["backtest", "--strategy", "bbi_kdj", "--start", "2024-01-01", "--end", "2024-01-31"]
    ) == 0
    assert captured["output_dir"] == Path("artifacts/backtest")
    assert captured["research_signal_mode"] is False


def test_mytrading_backtest_passes_research_signal_mode(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run_backtest(**kwargs):
        captured.update(kwargs)
        metrics = SimpleNamespace(
            total_return=0.0,
            annualized_return=0.0,
            win_rate=0.0,
            max_drawdown=0.0,
            sharpe_ratio=0.0,
            total_trades=0,
        )
        return SimpleNamespace(
            strategy_name=kwargs["strategy_name"],
            start_date=kwargs["start_date"],
            end_date=kwargs["end_date"],
            metrics=metrics,
        )

    monkeypatch.setattr(mytrading_cli, "run_backtest", fake_run_backtest)

    assert mytrading_cli.main([
        "backtest", "--strategy", "bbi_kdj", "--start", "2024-01-01",
        "--end", "2024-01-31", "--research-signal-mode",
    ]) == 0
    assert captured["research_signal_mode"] is True


def test_mytrading_backtest_passes_confirmation_signals(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run_backtest(**kwargs):
        captured.update(kwargs)
        metrics = SimpleNamespace(
            total_return=0.0, annualized_return=0.0, win_rate=0.0,
            max_drawdown=0.0, sharpe_ratio=0.0, total_trades=0,
        )
        return SimpleNamespace(
            strategy_name=kwargs["strategy_name"],
            start_date=kwargs["start_date"],
            end_date=kwargs["end_date"],
            metrics=metrics,
        )

    monkeypatch.setattr(mytrading_cli, "run_backtest", fake_run_backtest)

    assert mytrading_cli.main([
        "backtest", "--strategy", "bbi_kdj", "--start", "2024-01-01",
        "--end", "2024-01-31", "--confirm-signals", "big_bullish",
        "--confirm-lookback-days", "3",
    ]) == 0
    assert captured["confirm_signals"] == "big_bullish"
    assert captured["confirm_lookback_days"] == 3


def test_mytrading_web_command_is_removed() -> None:
    with pytest.raises(SystemExit):
        mytrading_cli._parse_args(["web"])
