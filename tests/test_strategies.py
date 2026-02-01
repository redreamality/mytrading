"""
选股策略模块测试
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mytrading.strategies import (
    StrategyBase,
    BBIKDJStrategy,
    PeakKDJStrategy,
    BBIShortLongStrategy,
    BreakoutVolumeStrategy,
    BigBullishStrategy,
    SuperB1Strategy,
    get_strategy,
    list_strategies,
    register,
)


def make_kline_df(n: int = 150, seed: int = 42, trend: str = "up") -> pd.DataFrame:
    """生成模拟 K 线数据"""
    rng = np.random.default_rng(seed)
    if trend == "up":
        close = 100 + np.cumsum(np.abs(rng.normal(0.1, 0.5, n)))
    elif trend == "down":
        close = 100 - np.cumsum(np.abs(rng.normal(0.1, 0.5, n)))
    else:
        close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + rng.uniform(0.5, 2, n)
    low = close - rng.uniform(0.5, 2, n)
    open_ = close + rng.uniform(-1, 1, n)
    volume = rng.integers(1000, 10000, n).astype(float)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


class TestStrategyRegistry:
    def test_list_strategies_returns_all(self):
        strategies = list_strategies()
        assert "bbi_kdj" in strategies
        assert "peak_kdj" in strategies
        assert "bbi_short_long" in strategies
        assert "breakout_volume" in strategies
        assert "big_bullish" in strategies
        assert "super_b1" in strategies

    def test_get_strategy_returns_instance(self):
        strategy = get_strategy("bbi_kdj")
        assert isinstance(strategy, BBIKDJStrategy)

    def test_get_strategy_with_params(self):
        strategy = get_strategy("bbi_kdj", j_threshold=-10)
        assert strategy.params.get("j_threshold") == -10

    def test_get_strategy_unknown_raises(self):
        with pytest.raises(KeyError):
            get_strategy("unknown_strategy")


class TestBBIKDJStrategy:
    def test_instantiation(self):
        strategy = BBIKDJStrategy()
        assert strategy.name == "bbi_kdj"

    def test_select_single_returns_bool(self):
        strategy = BBIKDJStrategy()
        df = make_kline_df(150)
        result = strategy.select_single(df)
        assert isinstance(result, bool)

    def test_select_single_empty_df(self):
        strategy = BBIKDJStrategy()
        df = pd.DataFrame()
        assert strategy.select_single(df) is False


class TestPeakKDJStrategy:
    def test_instantiation(self):
        strategy = PeakKDJStrategy()
        assert strategy.name == "peak_kdj"

    def test_select_single_returns_bool(self):
        strategy = PeakKDJStrategy()
        df = make_kline_df(150)
        result = strategy.select_single(df)
        assert isinstance(result, bool)


class TestBBIShortLongStrategy:
    def test_instantiation(self):
        strategy = BBIShortLongStrategy()
        assert strategy.name == "bbi_short_long"

    def test_select_single_returns_bool(self):
        strategy = BBIShortLongStrategy()
        df = make_kline_df(200)
        result = strategy.select_single(df)
        assert isinstance(result, bool)


class TestBreakoutVolumeStrategy:
    def test_instantiation(self):
        strategy = BreakoutVolumeStrategy()
        assert strategy.name == "breakout_volume"

    def test_select_single_returns_bool(self):
        strategy = BreakoutVolumeStrategy()
        df = make_kline_df(150)
        result = strategy.select_single(df)
        assert isinstance(result, bool)


class TestBigBullishStrategy:
    def test_instantiation(self):
        strategy = BigBullishStrategy()
        assert strategy.name == "big_bullish"

    def test_select_single_returns_bool(self):
        strategy = BigBullishStrategy()
        df = make_kline_df(150)
        result = strategy.select_single(df)
        assert isinstance(result, bool)


class TestSuperB1Strategy:
    def test_instantiation(self):
        # SuperB1 需要 B1_params 参数
        B1_params = {
            "j_threshold": -5,
            "bbi_min_window": 90,
            "max_window": 90,
            "price_range_pct": 100.0,
            "bbi_q_threshold": 0.05,
            "j_q_threshold": 0.10,
        }
        strategy = SuperB1Strategy(B1_params=B1_params)
        assert strategy.name == "super_b1"

    def test_select_single_returns_bool(self):
        B1_params = {
            "j_threshold": -5,
            "bbi_min_window": 90,
            "max_window": 90,
            "price_range_pct": 100.0,
            "bbi_q_threshold": 0.05,
            "j_q_threshold": 0.10,
        }
        strategy = SuperB1Strategy(B1_params=B1_params)
        df = make_kline_df(150)
        result = strategy.select_single(df)
        assert isinstance(result, bool)

    def test_instantiation_without_params_raises(self):
        with pytest.raises(ValueError, match="B1_params"):
            SuperB1Strategy()


class TestStrategyBase:
    def test_select_batch(self):
        strategy = BBIKDJStrategy()
        df1 = make_kline_df(150, seed=1)
        df2 = make_kline_df(150, seed=2)
        data = {"000001": df1, "000002": df2}
        date = pd.Timestamp("2024-05-01")
        picks = strategy.select(date, data)
        assert isinstance(picks, list)
        for code in picks:
            assert code in data
