from __future__ import annotations

import pandas as pd
import pytest

from mytrading.backtest.price_limit import is_limit_down_at_open


def _frame(opens: list[float], closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=len(opens), freq="D"),
            "open": opens,
            "high": [max(o, c) for o, c in zip(opens, closes)],
            "low": [min(o, c) for o, c in zip(opens, closes)],
            "close": closes,
            "volume": [1000.0] * len(opens),
        }
    )


def test_limit_down_at_open_blocks_next_open_sell() -> None:
    frame = _frame([10.0, 9.0], [10.0, 9.5])
    assert is_limit_down_at_open("000001", frame)


def test_limit_down_at_open_uses_open_even_if_close_recovers() -> None:
    frame = _frame([10.0, 9.1], [10.0, 9.8])
    assert not is_limit_down_at_open("000001", frame)


def test_limit_down_at_open_supports_growth_board_threshold() -> None:
    frame = _frame([10.0, 8.0], [10.0, 8.2])
    assert is_limit_down_at_open("300001", frame)


@pytest.mark.parametrize("opening,volume", [(11., 1000.), (10., 0.), (float("nan"), 1000.)])
def test_pending_buy_cannot_fill_at_blocked_open(opening, volume):
    from mytrading.backtest import BacktestConfig, BacktestEngine
    from mytrading.backtest.engine_pending import execute_pending_buys

    frame = _frame([10., opening], [10., 10.])
    frame["date"] = frame.date.dt.date
    frame.loc[1, "volume"] = volume
    engine = BacktestEngine(BacktestConfig(initial_capital=10000))
    cash = execute_pending_buys([("000001", frame.date[0])], {"000001": frame}, frame.date[1],
                                None, 5, **engine._trading_ctx())
    assert cash == 10000 and not engine.positions
