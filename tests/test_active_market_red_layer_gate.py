from __future__ import annotations

from datetime import date

import pandas as pd

from mytrading.backtest.signal_cache import build_signal_index
from mytrading.cli.decision import _strategy_metadata
from mytrading.cli.select import _run_strategy
from mytrading.close_decision import build_candidates_for_strategies
from mytrading.config import create_strategy_from_definition
from mytrading.factors import market_regime_from_active_market_state
from mytrading.market_data.active_market_gate import ActiveMarketRedLayerGate
from mytrading.market_data.active_market_regime import (
    build_active_market_regime_states,
    update_active_market_regime_state,
)
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies.base import StrategyBase
from mytrading.strategies.red_layer_gate_wrapper import RedLayerGatedStrategy
from mytrading.strategies.registry import register


@register("always_hit_red_layer_gate_test")
class AlwaysHitStrategy(StrategyBase):
    description = "测试策略：总是命中"

    def _validate_params(self) -> None:
        return None

    def _passes_filters(self, hist: pd.DataFrame) -> bool:
        return True

    def precompute_signals(self, data, trading_days):
        return {code: list(trading_days) for code in data}

    def select(self, date_input: pd.Timestamp, data: dict[str, pd.DataFrame]) -> list[str]:
        return list(data)


def test_0amv_gate_rebuilds_historical_regimes_from_daily(tmp_path) -> None:
    paths = _paths_with_0amv(tmp_path)
    gate = ActiveMarketRedLayerGate.from_paths(paths, {"block_regimes": ["bear"]})

    assert gate.decision_for(date(2026, 1, 2)).allowed is True
    blocked = gate.decision_for(date(2026, 1, 4))
    assert blocked.allowed is False
    assert blocked.regime == "bear"
    assert blocked.source_date == "2026-01-04"


def test_0amv_gate_honors_custom_switch_thresholds(tmp_path) -> None:
    paths = _paths_with_0amv(tmp_path)
    gate = ActiveMarketRedLayerGate.from_paths(
        paths,
        {
            "block_regimes": ["bear"],
            "bull_start_threshold": 0.055,
            "bear_start_threshold": -0.015,
        },
    )

    decision = gate.decision_for(date(2026, 1, 3))

    assert decision.allowed is False
    assert decision.regime == "bear"
    assert gate.metadata()["bull_start_threshold"] == 0.055
    assert gate.metadata()["bear_start_threshold"] == -0.015


def test_custom_threshold_gate_does_not_relabel_default_persisted_state(tmp_path) -> None:
    paths = _paths(tmp_path)
    update_active_market_regime_state(paths=paths, df=_regime_frame())

    gate = ActiveMarketRedLayerGate.from_paths(
        paths,
        {
            "bull_start_threshold": 0.055,
            "bear_start_threshold": -0.015,
            "missing_data": "allow",
        },
    )

    decision = gate.decision_for(date(2026, 1, 4))

    assert decision.regime == "missing"
    assert decision.allowed is True


def test_active_market_state_converts_to_market_regime_input(tmp_path) -> None:
    df = _write_0amv_daily(_paths(tmp_path))
    regime = market_regime_from_active_market_state(build_active_market_regime_states(df)[-1])

    assert regime.label == "bear"
    assert regime.allow_new_entries is False
    assert regime.source == "0amv"


def test_disabled_gate_keeps_strategy_behavior_unchanged(tmp_path) -> None:
    paths = _paths_with_0amv(tmp_path)
    data = {"AAA": _stock_frame()}
    strategy = create_strategy_from_definition(
        "always_hit_red_layer_gate_test",
        {"red_layer_gate": {"enabled": False}},
        paths=paths,
    )

    assert strategy.precompute_signals(data, _days()) == {"AAA": _days()}
    assert strategy.select(pd.Timestamp("2026-01-04"), data) == ["AAA"]


def test_enabled_gate_without_paths_honors_missing_data_policy() -> None:
    data = {"AAA": _stock_frame()}
    allow_strategy = create_strategy_from_definition(
        "always_hit_red_layer_gate_test",
        {"red_layer_gate": {"enabled": True, "missing_data": "allow"}},
    )
    block_strategy = create_strategy_from_definition(
        "always_hit_red_layer_gate_test",
        {"red_layer_gate": {"enabled": True, "missing_data": "block"}},
    )

    assert allow_strategy.select(pd.Timestamp("2026-01-04"), data) == ["AAA"]
    assert block_strategy.select(pd.Timestamp("2026-01-04"), data) == []


def test_enabled_gate_filters_precompute_and_select(tmp_path) -> None:
    paths = _paths_with_0amv(tmp_path)
    gate = ActiveMarketRedLayerGate.from_paths(paths, {"block_regimes": ["bear"]})
    strategy = RedLayerGatedStrategy(AlwaysHitStrategy(), gate)
    data = {"AAA": _stock_frame()}

    assert strategy.precompute_signals(data, _days()) == {"AAA": [date(2026, 1, 2)]}
    assert strategy.select(pd.Timestamp("2026-01-04"), data) == []
    assert strategy.get_strategy_metadata()["red_layer_gate"]["filtered_count"] == 2


def test_selection_backtest_and_decision_share_configured_gate(tmp_path) -> None:
    paths = _paths_with_0amv(tmp_path)
    data = {"AAA": _stock_frame()}
    strategy = create_strategy_from_definition(
        "always_hit_red_layer_gate_test",
        {"red_layer_gate": {"enabled": True, "block_regimes": ["bear"]}},
        paths=paths,
    )

    selection = _run_strategy(strategy, pd.Timestamp("2026-01-04"), data)
    signal_index = build_signal_index(strategy, data, [date(2026, 1, 4)])
    candidates = build_candidates_for_strategies(
        strategies=[strategy],
        decision_date=date(2026, 1, 4),
        data=data,
    )

    assert selection.picks == []
    assert signal_index == {}
    assert candidates == []
    assert selection.metadata["red_layer_gate"]["latest_regime"] == "bear"
    assert _strategy_metadata([strategy])[strategy.name]["red_layer_gate"]["filtered_count"] == 3


def _paths(tmp_path) -> MarketDataPaths:
    return MarketDataPaths(tmp_path / "data")


def _paths_with_0amv(tmp_path) -> MarketDataPaths:
    paths = _paths(tmp_path)
    _write_0amv_daily(paths)
    return paths


def _write_0amv_daily(paths: MarketDataPaths) -> pd.DataFrame:
    paths.active_market_value_dir.mkdir(parents=True, exist_ok=True)
    df = _regime_frame()
    df.to_csv(paths.active_market_value_daily_path, index=False, encoding="utf-8-sig")
    return df


def _regime_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=4, freq="D").date,
            "open": [100.0, 105.0, 103.0, 100.0],
            "high": [100.0, 106.0, 104.0, 101.0],
            "low": [99.0, 104.0, 102.0, 99.0],
            "close": [100.0, 105.0, 103.0, 100.0],
            "volume": [1, 1, 1, 1],
            "amount": [1, 1, 1, 1],
        }
    )


def _days() -> list[date]:
    return [date(2026, 1, 2), date(2026, 1, 4)]


def _stock_frame() -> pd.DataFrame:
    periods = 140
    closes = [10.0 + index * 0.02 for index in range(periods)]
    return pd.DataFrame(
        {
            "date": pd.date_range(end="2026-01-04", periods=periods, freq="D").date,
            "open": closes,
            "high": [value + 0.2 for value in closes],
            "low": [value - 0.2 for value in closes],
            "close": closes,
            "volume": [1000.0] * periods,
        }
    )
