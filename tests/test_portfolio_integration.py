"""
Portfolio 与 BacktestEngine 集成测试
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from mytrading.backtest import BacktestEngine, BacktestConfig
from mytrading.portfolio import Portfolio
from mytrading.strategies import BBIKDJStrategy
from conftest import make_kline_df


class TestPortfolioIntegration:
    """Portfolio 与 BacktestEngine 集成测试"""

    def test_backtest_engine_has_portfolio(self):
        config = BacktestConfig(initial_capital=100000.0)
        engine = BacktestEngine(config)

        assert hasattr(engine, "portfolio")
        assert isinstance(engine.portfolio, Portfolio)
        assert engine.portfolio.cash == 100000.0

    def test_backtest_result_has_daily_records(self):
        """测试回测结果包含每日记录"""
        strategy = BBIKDJStrategy()
        config = BacktestConfig(initial_capital=100000.0)
        engine = BacktestEngine(config)

        data = {
            "000001": make_kline_df(150, seed=1),
            "000002": make_kline_df(150, seed=2),
        }

        result = engine.run(strategy, data, "2024-03-01", "2024-05-01")

        # 验证 daily_records 存在且不为空
        assert hasattr(result, "daily_records")
        assert len(result.daily_records) > 0

        # 验证每日记录结构
        first_record = result.daily_records[0]
        assert hasattr(first_record, "date")
        assert hasattr(first_record, "cash")
        assert hasattr(first_record, "equity")
        assert hasattr(first_record, "position_ratio")
        assert hasattr(first_record, "holdings")
        assert hasattr(first_record, "trades_today")

        # 验证 DataFrame 方法
        daily_summary = result.get_daily_summary()
        assert isinstance(daily_summary, pd.DataFrame)
        assert "date" in daily_summary.columns
        assert "equity" in daily_summary.columns
        assert "position_ratio" in daily_summary.columns

        all_trades = result.get_all_trades()
        assert isinstance(all_trades, pd.DataFrame)
