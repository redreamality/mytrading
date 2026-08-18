from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from mytrading.backtest.signal_cache import build_signal_index
from mytrading.cli.select import _run_strategy
from mytrading.close_decision import build_candidates_for_strategies
from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.red_layer_gate_wrapper import RedLayerGatedStrategy
from mytrading.strategies.registry import get_strategy, register
from mytrading.strategies.zhixing_uptrend_gate_wrapper import ZhixingUptrendGatedStrategy


@register("always_hit_zhixing_uptrend_gate_test")
class AlwaysHitZhixingUptrendStrategy(StrategyBase):
    description = "测试策略：总是命中"

    def _validate_params(self) -> None:
        return None

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return True

    def precompute_signals(self, data, trading_days):
        return {code: list(trading_days) for code in data}

    def select(self, date_input: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        return list(data)


def test_registry_wraps_every_strategy_with_zhixing_uptrend_gate() -> None:
    strategy = get_strategy("always_hit_zhixing_uptrend_gate_test")

    assert isinstance(strategy, ZhixingUptrendGatedStrategy)
    assert isinstance(strategy.inner, AlwaysHitZhixingUptrendStrategy)


def test_gate_filters_select_single_and_precompute_consistently() -> None:
    strategy = get_strategy("always_hit_zhixing_uptrend_gate_test")
    target = date(2025, 5, 20)
    data = {
        "UP": _line_frame("up"),
        "DOWN": _line_frame("down"),
        "SHORT": _line_frame("up", periods=100),
    }

    assert strategy.select(pd.Timestamp(target), data) == ["UP"]
    assert strategy.select_single(data["UP"]) is True
    assert strategy.select_single(data["DOWN"]) is False
    assert strategy.select_single(data["SHORT"]) is False
    assert strategy.precompute_signals(data, [target]) == {"UP": [target]}


def test_gate_exposes_structured_factor_evidence() -> None:
    strategy = get_strategy("always_hit_zhixing_uptrend_gate_test")
    frame = _line_frame("up")

    assert strategy.get_factor_hits(frame) == [
        "ZX_WHITE_ABOVE_YELLOW",
        "CLOSE_ABOVE_ZX_YELLOW",
    ]
    assert strategy.get_factor_snapshots(frame)["zhixing_uptrend_gate"]["passed"] is True
    assert strategy.get_strategy_metadata()["zhixing_uptrend_gate"]["enabled"] is True


def test_all_configured_strategies_use_zhixing_uptrend_gate() -> None:
    config = load_strategies_config()

    for name, definition in config.items():
        strategy = create_strategy_from_definition(name, definition)
        if isinstance(strategy, RedLayerGatedStrategy):
            strategy = strategy.inner
        assert isinstance(strategy, ZhixingUptrendGatedStrategy), name


def test_selection_backtest_and_decision_share_zhixing_uptrend_gate() -> None:
    strategy = get_strategy("always_hit_zhixing_uptrend_gate_test")
    target = date(2025, 5, 20)
    data = {"UP": _line_frame("up"), "DOWN": _line_frame("down")}

    selection = _run_strategy(strategy, pd.Timestamp(target), data)
    signal_index = build_signal_index(strategy, data, [target])
    candidates = build_candidates_for_strategies(
        strategies=[strategy],
        decision_date=target,
        data=data,
    )

    assert selection.picks == ["UP"]
    assert signal_index == {target: ["UP"]}
    assert [candidate.code for candidate in candidates] == ["UP"]
    assert candidates[0].factor_snapshots["zhixing_uptrend_gate"]["passed"] is True


def _line_frame(direction: str, *, periods: int = 140) -> pd.DataFrame:
    dates = pd.date_range(end="2025-05-20", periods=periods, freq="D")
    start, end = (10.0, 20.0) if direction == "up" else (20.0, 10.0)
    closes = np.linspace(start, end, periods)
    return pd.DataFrame(
        {
            "date": dates.date,
            "open": closes,
            "high": closes + 0.2,
            "low": closes - 0.2,
            "close": closes,
            "volume": [1000.0] * periods,
        }
    )
