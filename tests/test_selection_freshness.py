from __future__ import annotations

import pandas as pd

from mytrading.cli.select import SelectionResult, _consolidate_picks, _run_strategy
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import StrategyBase


class AlwaysPassStrategy(StrategyBase):
    name = "always_pass"

    def _validate_params(self) -> None:
        return None

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return True

    def get_initial_stop_price(self, hist: pd.DataFrame) -> float | None:
        return float(hist["low"].iloc[-1]) - 0.1


def test_select_requires_bar_on_selection_date() -> None:
    strategy = AlwaysPassStrategy()
    data = {
        "fresh": _frame(["2026-05-07", "2026-05-08"]),
        "stale": _frame(["2026-05-06", "2026-05-07"]),
    }

    picks = strategy.select(pd.Timestamp("2026-05-08"), data)

    assert picks == ["fresh"]


def test_run_strategy_returns_stop_prices() -> None:
    result = _run_strategy(
        AlwaysPassStrategy(),
        pd.Timestamp("2026-05-08"),
        {"000001": _frame(["2026-05-08"])},
    )

    assert result.stop_prices == {"000001": 9.4}


def test_consolidated_selection_includes_stop_price(tmp_path) -> None:
    result = SelectionResult(
        strategy="always_pass",
        strategy_alias="Always",
        date="2026-05-08",
        picks=["000001"],
        total_stocks=1,
        elapsed_seconds=0.1,
        stop_prices={"000001": 9.4},
    )

    rows = _consolidate_picks(
        [result],
        {"000001": _frame(["2026-05-08"])},
        pd.Timestamp("2026-05-08"),
        MarketDataPaths(tmp_path),
    )

    assert rows[0]["计划止损价"] == 9.4


def test_select_requires_bar_on_selection_date_with_string_dates() -> None:
    strategy = AlwaysPassStrategy()
    data = {
        "fresh": _frame(["2026-05-07", "2026-05-08"], as_string=True),
        "stale": _frame(["2026-05-06", "2026-05-07"], as_string=True),
    }

    picks = strategy.select(pd.Timestamp("2026-05-08"), data)

    assert picks == ["fresh"]


def test_select_rejects_zero_liquidity_selection_bar() -> None:
    strategy = AlwaysPassStrategy()
    data = {
        "tradable": _frame(["2026-05-08"]),
        "halted": _frame(["2026-05-08"], volume=5.877e-39, amount=5.877e-39),
    }

    picks = strategy.select(pd.Timestamp("2026-05-08"), data)

    assert picks == ["tradable"]


def test_select_single_rejects_zero_liquidity_latest_bar() -> None:
    strategy = AlwaysPassStrategy()

    assert strategy.select_single(_frame(["2026-05-08"], volume=5.877e-39, amount=5.877e-39)) is False


def _frame(
    days: list[str],
    *,
    as_string: bool = False,
    volume: float = 1000.0,
    amount: float = 10200.0,
) -> pd.DataFrame:
    dates = days if as_string else pd.to_datetime(days)
    return pd.DataFrame(
        {
            "date": dates,
            "open": [10.0] * len(days),
            "high": [10.5] * len(days),
            "low": [9.5] * len(days),
            "close": [10.2] * len(days),
            "volume": [volume] * len(days),
            "amount": [amount] * len(days),
        }
    )
