from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.stoploss import PositionInfo
from mytrading.strategies import ZhixingFirstYellowPullbackStrategy


def test_one_bar_stop_anchors_to_executed_buy_bar_low() -> None:
    strategy = ZhixingFirstYellowPullbackStrategy(
        stop_anchor="buy_bar",
        stop_tick_buffer=0.05,
        stop_use_close=True,
    )
    position = PositionInfo(
        "600183",
        date(2026, 7, 15),
        10.0,
        1000,
        {"entry_low": 9.8, "entry_buy_bar_low": 9.6},
    )
    bar = pd.Series({"close": 9.54, "low": 9.5})

    triggered, reason = strategy.get_stop_loss().should_exit(position, bar, _exit_frame())

    assert triggered is True
    assert "9.55" in reason


def test_yellow_line_stop_waits_for_second_close_below() -> None:
    strategy = ZhixingFirstYellowPullbackStrategy(yellow_exit_confirm_days=2)
    position = _yellow_stop_position()
    first_breach = _exit_frame(
        closes=[10.1, 9.9],
        yellows=[10.0, 10.0],
    )
    second_breach = _exit_frame(
        closes=[10.1, 9.9, 9.8],
        yellows=[10.0, 10.0, 10.0],
    )

    assert strategy.get_stop_loss().should_exit(
        position, first_breach.iloc[-1], first_breach
    ) == (False, "")
    triggered, reason = strategy.get_stop_loss().should_exit(
        position, second_breach.iloc[-1], second_breach
    )

    assert triggered is True
    assert "连续 2 日收盘低于黄线" in reason
    assert "9.80 < 10.00" in reason


def test_yellow_line_stop_resets_after_close_reclaims_line() -> None:
    strategy = ZhixingFirstYellowPullbackStrategy(yellow_exit_confirm_days=2)
    position = _yellow_stop_position()
    reclaimed = _exit_frame(
        closes=[10.1, 9.9, 10.05],
        yellows=[10.0, 10.0, 10.0],
    )
    later_second_breach = _exit_frame(
        closes=[10.1, 9.9, 10.05, 9.95, 9.9],
        yellows=[10.0] * 5,
    )

    assert strategy.get_stop_loss().should_exit(
        position, reclaimed.iloc[-1], reclaimed
    ) == (False, "")
    assert strategy.get_stop_loss().should_exit(
        position, later_second_breach.iloc[-1], later_second_breach
    )[0] is True


def test_release_profit_trims_only_once() -> None:
    strategy = ZhixingFirstYellowPullbackStrategy(
        fly_activate_profit=0.05,
        fly_pullback_pct=0.03,
        fly_trim_ratio=0.5,
        white_exit_confirm_days=0,
    )
    position = _position()
    history = _exit_frame(closes=[10.0, 10.8, 10.4], whites=[9.9, 10.2, 10.3])

    first = strategy.get_sell_signal(position, history.iloc[-1], history)
    second = strategy.get_sell_signal(position, history.iloc[-1], history)

    assert first[0] is True
    assert first[2] == 0.5
    assert "放飞" in first[1]
    assert second == (False, "")


def test_white_exit_requires_profit_and_prior_reclaim() -> None:
    strategy = ZhixingFirstYellowPullbackStrategy(
        fly_trim_ratio=0.0,
        white_exit_min_profit=0.03,
        white_exit_confirm_days=1,
    )
    position = _position()
    unarmed = _exit_frame(closes=[10.0, 10.1, 9.9], whites=[10.2, 10.2, 10.1])
    armed = _exit_frame(closes=[10.0, 10.4, 10.2], whites=[10.1, 10.2, 10.3])

    assert strategy.get_sell_signal(position, unarmed.iloc[-1], unarmed) == (False, "")
    decision = strategy.get_sell_signal(position, armed.iloc[-1], armed)

    assert decision[0] is True
    assert "白线止盈" in decision[1]
    assert position.entry_context["first_yellow_white_armed"] is True


def test_trade_profile_does_not_claim_disabled_fly_trim() -> None:
    strategy = ZhixingFirstYellowPullbackStrategy(fly_trim_ratio=0.0)

    profile = strategy.get_trade_profile()
    exit_plan = strategy.get_exit_plan()

    assert "放飞一次减仓" not in profile["holding_profile"]
    assert any("连续 2 日收盘低于黄线" in line for line in exit_plan)


def _position() -> PositionInfo:
    return PositionInfo(
        "600183",
        date(2026, 7, 15),
        10.0,
        1000,
        {"first_yellow_fly_done": False, "first_yellow_white_armed": False},
    )


def _yellow_stop_position() -> PositionInfo:
    return PositionInfo(
        "600183",
        date(2026, 7, 15),
        10.0,
        1000,
        {"entry_low": 9.5, "entry_buy_bar_low": 9.5},
    )


def _exit_frame(
    *,
    closes: list[float] | None = None,
    whites: list[float] | None = None,
    yellows: list[float] | None = None,
) -> pd.DataFrame:
    closes = closes or [10.0, 10.0, 10.0]
    whites = whites or [9.9] * len(closes)
    yellows = yellows or [9.8] * len(closes)
    dates = pd.date_range("2026-07-15", periods=len(closes), freq="B")
    return pd.DataFrame(
        {
            "date": dates,
            "open": closes,
            "high": [value + 0.2 for value in closes],
            "low": [value - 0.2 for value in closes],
            "close": closes,
            "volume": [1000.0] * len(closes),
            "amount": [10000.0] * len(closes),
            "zx_white": whites,
            "zx_yellow": yellows,
        }
    )
