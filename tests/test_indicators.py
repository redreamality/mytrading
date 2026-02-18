# ABOUTME: 技术指标模块测试，覆盖 KDJ（含向量化等价验证）、BBI、DIF 指标计算及超卖判定。
"""
技术指标模块测试
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mytrading.indicators import (
    compute_kdj,
    compute_bbi,
    compute_rsv,
    compute_dif,
    compute_macd,
    validate_kdj_oversold,
    bbi_deriv_uptrend,
)


def make_kline_df(n: int = 100, seed: int = 42) -> pd.DataFrame:
    """生成模拟 K 线数据"""
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + rng.uniform(0.5, 2, n)
    low = close - rng.uniform(0.5, 2, n)
    open_ = close + rng.uniform(-1, 1, n)
    volume = rng.integers(1000, 10000, n)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


class TestKDJ:
    def test_compute_kdj_returns_kdj_columns(self):
        df = make_kline_df(50)
        result = compute_kdj(df, n=9)
        assert "K" in result.columns
        assert "D" in result.columns
        assert "J" in result.columns
        assert len(result) == 50

    def test_compute_kdj_initial_values(self):
        df = make_kline_df(10)
        result = compute_kdj(df, n=9)
        # 第一个值应该是 50
        assert result.iloc[0]["K"] == 50.0
        assert result.iloc[0]["D"] == 50.0

    def test_compute_kdj_empty_df(self):
        df = pd.DataFrame(columns=["high", "low", "close"])
        result = compute_kdj(df)
        assert result.empty
        assert "K" in result.columns

    def test_validate_kdj_oversold_absolute_threshold(self):
        df = make_kline_df(100)
        kdj = compute_kdj(df)
        # 设置一个很高的阈值，应该返回 True
        assert validate_kdj_oversold(kdj, j_threshold=200, j_q_threshold=0.1, max_window=90)

    def test_validate_kdj_oversold_quantile(self):
        df = make_kline_df(100)
        kdj = compute_kdj(df)
        # 使用分位数阈值
        result = validate_kdj_oversold(kdj, j_threshold=-100, j_q_threshold=0.5, max_window=90)
        assert isinstance(result, bool)


    def test_compute_kdj_vectorized_equivalence(self):
        """验证向量化 KDJ 实现与原始 for 循环实现完全等价"""

        def _compute_kdj_loop(df, n=9):
            """原始 for 循环实现（参考基准）"""
            low_n = df["low"].rolling(window=n, min_periods=1).min()
            high_n = df["high"].rolling(window=n, min_periods=1).max()
            rsv = (df["close"] - low_n) / (high_n - low_n + 1e-9) * 100
            K = np.zeros(len(df), dtype=float)
            D = np.zeros(len(df), dtype=float)
            for i in range(len(df)):
                if i == 0:
                    K[i] = D[i] = 50.0
                else:
                    K[i] = 2 / 3 * K[i - 1] + 1 / 3 * rsv.iloc[i]
                    D[i] = 2 / 3 * D[i - 1] + 1 / 3 * K[i]
            J = 3 * K - 2 * D
            return df.assign(K=K, D=D, J=J)

        for seed in [42, 123, 999]:
            for n_rows in [10, 50, 200, 500]:
                df = make_kline_df(n_rows, seed=seed)
                old = _compute_kdj_loop(df)
                new = compute_kdj(df)
                assert np.allclose(old["K"].values, new["K"].values, atol=1e-10), (
                    f"K mismatch: seed={seed}, n={n_rows}"
                )
                assert np.allclose(old["D"].values, new["D"].values, atol=1e-10), (
                    f"D mismatch: seed={seed}, n={n_rows}"
                )
                assert np.allclose(old["J"].values, new["J"].values, atol=1e-10), (
                    f"J mismatch: seed={seed}, n={n_rows}"
                )


class TestBBI:
    def test_compute_bbi_returns_series(self):
        df = make_kline_df(50)
        bbi = compute_bbi(df)
        assert isinstance(bbi, pd.Series)
        assert len(bbi) == 50

    def test_compute_bbi_formula(self):
        df = make_kline_df(30)
        bbi = compute_bbi(df)
        # 手动计算最后一个值验证
        ma3 = df["close"].rolling(3).mean().iloc[-1]
        ma6 = df["close"].rolling(6).mean().iloc[-1]
        ma12 = df["close"].rolling(12).mean().iloc[-1]
        ma24 = df["close"].rolling(24).mean().iloc[-1]
        expected = (ma3 + ma6 + ma12 + ma24) / 4
        assert np.isclose(bbi.iloc[-1], expected)

    def test_bbi_deriv_uptrend_monotonic(self):
        # 构造单调上升的 BBI
        bbi = pd.Series([100, 101, 102, 103, 104, 105])
        assert bbi_deriv_uptrend(bbi, min_window=3, q_threshold=0.0)

    def test_bbi_deriv_uptrend_with_tolerance(self):
        # 有少量下降但整体上升
        bbi = pd.Series([100, 101, 100.5, 102, 103, 104])
        # q_threshold=0 应该失败（要求严格单调）
        assert not bbi_deriv_uptrend(bbi, min_window=6, q_threshold=0.0)
        # q_threshold=0.2 应该通过（允许 20% 的下降）
        assert bbi_deriv_uptrend(bbi, min_window=3, q_threshold=0.2)

    def test_bbi_deriv_uptrend_too_short(self):
        bbi = pd.Series([100, 101])
        assert not bbi_deriv_uptrend(bbi, min_window=5)


class TestRSV:
    def test_compute_rsv_returns_series(self):
        df = make_kline_df(50)
        rsv = compute_rsv(df, n=9)
        assert isinstance(rsv, pd.Series)
        assert len(rsv) == 50

    def test_compute_rsv_range(self):
        df = make_kline_df(100)
        rsv = compute_rsv(df, n=9)
        # RSV 应该在 0-100 之间
        valid_rsv = rsv.dropna()
        assert valid_rsv.min() >= 0
        assert valid_rsv.max() <= 100


class TestMACD:
    def test_compute_dif_returns_series(self):
        df = make_kline_df(50)
        dif = compute_dif(df)
        assert isinstance(dif, pd.Series)
        assert len(dif) == 50

    def test_compute_macd_returns_dataframe(self):
        df = make_kline_df(50)
        result = compute_macd(df)
        assert isinstance(result, pd.DataFrame)
        assert "DIF" in result.columns
        assert "DEA" in result.columns
        assert "MACD" in result.columns
