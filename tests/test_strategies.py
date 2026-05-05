# ABOUTME: 选股策略模块测试，覆盖 BBIKDJStrategy、PeakKDJStrategy、SuperB1Strategy 及预计算信号一致性验证。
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
    InstAccumulationStrategy,
    ZhixingB2Strategy,
    ZhixingB3BasicStrategy,
    ZhixingPullTicketStrategy,
    ZhixingBrickTurnStrategy,
    get_strategy,
    list_strategies,
    register,
)


from conftest import make_kline_df


class TestStrategyRegistry:
    def test_list_strategies_returns_all(self):
        strategies = list_strategies()
        assert "bbi_kdj" in strategies
        assert "peak_kdj" in strategies
        assert "bbi_short_long" in strategies
        assert "breakout_volume" in strategies
        assert "big_bullish" in strategies
        assert "super_b1" in strategies
        assert "inst_accumulation" in strategies
        assert "zhixing_b2" in strategies
        assert "zhixing_b3_basic" in strategies
        assert "zhixing_pull_ticket" in strategies
        assert "zhixing_brick_turn" in strategies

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


class TestInstAccumulationStrategy:
    def test_instantiation(self):
        strategy = InstAccumulationStrategy()
        assert strategy.name == "inst_accumulation"

    def test_select_single_returns_bool(self):
        strategy = InstAccumulationStrategy()
        df = make_kline_df(220, seed=11, trend="up")
        result = strategy.select_single(df)
        assert isinstance(result, bool)


class TestZhixingBlueFactorStrategies:
    def test_instantiation(self):
        assert ZhixingB2Strategy().name == "zhixing_b2"
        assert ZhixingB3BasicStrategy().name == "zhixing_b3_basic"
        assert ZhixingPullTicketStrategy().name == "zhixing_pull_ticket"
        assert ZhixingBrickTurnStrategy().name == "zhixing_brick_turn"

    def test_select_single_returns_bool(self):
        df = make_kline_df(180, seed=21, trend="up")
        for strategy in [
            ZhixingB2Strategy(),
            ZhixingB3BasicStrategy(),
            ZhixingPullTicketStrategy(),
            ZhixingBrickTurnStrategy(),
        ]:
            assert isinstance(strategy.select_single(df), bool)


class TestPrecomputeSignals:
    """precompute_signals 预计算信号测试"""

    def test_precompute_signals_return_type(self):
        """precompute_signals 返回类型正确 (dict[str, list[date]])"""
        from datetime import date as dt_date
        strategy = BBIKDJStrategy()
        data = {}
        for i, seed in enumerate([1, 2, 3, 10, 42]):
            data[f"00000{i}"] = make_kline_df(150, seed=seed)

        trading_days = [
            d.date()
            for d in pd.date_range("2024-03-01", "2024-05-01", freq="B")
        ]

        result = strategy.precompute_signals(data, trading_days)

        # 返回值应为 dict 而非 None
        assert isinstance(result, dict)

        # 每个 value 都是 list[date]
        for code, dates in result.items():
            assert isinstance(code, str), f"key should be str, got {type(code)}"
            assert isinstance(dates, list), f"value should be list, got {type(dates)}"
            for d in dates:
                assert isinstance(d, dt_date), (
                    f"date should be datetime.date, got {type(d)}"
                )

    def test_precompute_signals_consistency(self):
        """预计算信号与逐日 select() 结果一致"""
        strategy = BBIKDJStrategy()
        # 生成多只股票数据
        data = {}
        for i, seed in enumerate([1, 2, 3, 10, 42, 77, 99]):
            data[f"00000{i}"] = make_kline_df(150, seed=seed)

        # 交易日范围
        from datetime import date as dt_date
        trading_days = [
            d.date()
            for d in pd.date_range("2024-03-01", "2024-05-01", freq="B")
        ]

        # 预计算路径
        precomputed = strategy.precompute_signals(data, trading_days)
        assert precomputed is not None

        # 逐日 select 路径
        select_signals: dict[str, list] = {}
        for day in trading_days:
            ts = pd.Timestamp(day)
            picks = strategy.select(ts, data)
            for code in picks:
                select_signals.setdefault(code, []).append(day)

        # 比较结果
        all_codes = set(list(precomputed.keys()) + list(select_signals.keys()))
        for code in all_codes:
            pre_dates = sorted(precomputed.get(code, []))
            sel_dates = sorted(select_signals.get(code, []))
            assert pre_dates == sel_dates, (
                f"Mismatch for {code}: precomputed={pre_dates}, select={sel_dates}"
            )

    def test_precompute_signals_empty_trading_days(self):
        """空交易日列表返回空 dict"""
        strategy = BBIKDJStrategy()
        data = {"000001": make_kline_df(150)}
        result = strategy.precompute_signals(data, [])
        assert result == {}

    def test_precompute_fallback_for_base_strategy(self):
        """不支持预计算的策略返回 None"""
        # PeakKDJStrategy 没有实现 precompute_signals，应该返回 None
        strategy = PeakKDJStrategy()
        data = {"000001": make_kline_df(150)}
        from datetime import date as dt_date
        trading_days = [dt_date(2024, 5, 1)]
        result = strategy.precompute_signals(data, trading_days)
        assert result is None


class TestBBIUptrendFast:
    """_check_bbi_uptrend_fast 与 bbi_deriv_uptrend 一致性测试"""

    def test_fast_matches_original(self):
        """_check_bbi_uptrend_fast 与 bbi_deriv_uptrend 在多种数据上结果一致"""
        from mytrading.indicators import compute_bbi, bbi_deriv_uptrend

        strategy = BBIKDJStrategy()

        for seed in range(20):
            for trend in ("up", "down", "flat"):
                df = make_kline_df(150, seed=seed, trend=trend)
                bbi_series = compute_bbi(df)

                # 模拟 _prepare_history 截取
                tail_len = strategy.max_window + 20
                bbi_tail = bbi_series.iloc[-tail_len:]

                # 原始 bbi_deriv_uptrend（基于 pd.Series）
                original = bbi_deriv_uptrend(
                    bbi_tail,
                    min_window=strategy.bbi_min_window,
                    max_window=strategy.max_window,
                    q_threshold=strategy.bbi_q_threshold,
                )

                # 快速版（基于 np.ndarray）
                fast = strategy._check_bbi_uptrend_fast(bbi_tail.values)

                assert original == fast, (
                    f"Mismatch: seed={seed}, trend={trend}, "
                    f"original={original}, fast={fast}"
                )

    def test_fast_with_leading_nans(self):
        """带前导 NaN 的 BBI 数据也应一致"""
        from mytrading.indicators import compute_bbi, bbi_deriv_uptrend

        strategy = BBIKDJStrategy()
        df = make_kline_df(80, seed=5, trend="up")
        bbi_series = compute_bbi(df)

        # 前 23 个值为 NaN（因 MA24 需要 24 个数据点）
        assert bbi_series.isna().any()

        original = bbi_deriv_uptrend(
            bbi_series,
            min_window=strategy.bbi_min_window,
            max_window=strategy.max_window,
            q_threshold=strategy.bbi_q_threshold,
        )
        fast = strategy._check_bbi_uptrend_fast(bbi_series.values)
        assert original == fast

    def test_fast_too_short_returns_false(self):
        """数据不足 bbi_min_window 时返回 False"""
        strategy = BBIKDJStrategy()
        short_bbi = np.array([1.0, 2.0, 3.0])  # 长度 3 < bbi_min_window=20
        assert strategy._check_bbi_uptrend_fast(short_bbi) is False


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
