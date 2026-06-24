from __future__ import annotations

import pandas as pd

from mytrading.close_decision.model_portfolio import ModelPosition
from mytrading.close_decision.zhixing_lifecycle import evaluate_zhixing_lifecycle


def test_white_line_break_exits_full_position() -> None:
    position = _line_lifecycle_position()
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=3, freq="D"),
            "open": [10.0, 10.4, 10.3],
            "high": [10.2, 10.5, 10.4],
            "low": [9.9, 10.1, 10.0],
            "close": [10.0, 10.4, 10.2],
            "volume": [1000.0, 1000.0, 1000.0],
            "zx_white": [10.1, 10.3, 10.5],
            "zx_yellow": [9.5, 9.6, 9.7],
        }
    )

    decision = evaluate_zhixing_lifecycle(position, history)

    assert decision is not None
    assert decision.action == "sell"
    assert decision.reason_key == "white_line_exit"
    assert decision.sell_ratio == 1.0


def test_white_line_break_waits_before_post_rise_activation() -> None:
    position = _line_lifecycle_position()
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=3, freq="D"),
            "open": [10.0, 10.05, 10.02],
            "high": [10.1, 10.08, 10.05],
            "low": [9.9, 9.98, 9.95],
            "close": [10.0, 10.05, 10.02],
            "volume": [1000.0, 1000.0, 1000.0],
            "zx_white": [10.1, 10.15, 10.2],
            "zx_yellow": [9.5, 9.6, 9.7],
        }
    )

    decision = evaluate_zhixing_lifecycle(position, history)

    assert decision is None


def test_post_profit_round_trip_exits_at_buy_price() -> None:
    position = _line_lifecycle_position()
    position.entry_context.update(
        {
            "release_profit_done": True,
            "use_line_defense_lifecycle": False,
            "patience_days": 10,
        }
    )
    history = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=3, freq="D"),
            "open": [10.0, 10.8, 10.0],
            "high": [10.1, 11.0, 10.1],
            "low": [9.9, 10.6, 9.9],
            "close": [10.0, 10.8, 10.0],
            "volume": [1000.0, 1000.0, 1000.0],
        }
    )

    decision = evaluate_zhixing_lifecycle(position, history)

    assert decision is not None
    assert decision.action == "sell"
    assert decision.reason_key == "post_profit_round_trip"


def _line_lifecycle_position() -> ModelPosition:
    position = ModelPosition(
        code="000001",
        strategy_name="zhixing_b2_key_k",
        strategy_alias="知行B2关键K",
        strategy_params={},
        entry_date="2024-01-02",
        entry_price=10.0,
        shares=1000,
        current_price=10.2,
        entry_context={
            "use_zhixing_lifecycle": True,
            "use_line_defense_lifecycle": True,
            "use_release_profit_lifecycle": False,
            "patience_days": 10,
            "white_line_sell_ratio": 0.5,
        },
        initial_stop_price=9.0,
        initial_stop_source="entry_context_low",
        exit_plan=[],
        profile={},
        rationale=[],
    )
    return position
