"""
仓位管理模块测试
"""
from __future__ import annotations

import pytest

from mytrading.position import KellyConfig, KellyPositionSizer


class TestKellyConfig:
    def test_default_config(self):
        config = KellyConfig()
        assert config.max_position == 0.25
        assert config.min_position == 0.05
        assert config.kelly_fraction == 0.5
        assert config.default_position == 0.1
        assert config.min_trades == 10

    def test_custom_config(self):
        config = KellyConfig(
            max_position=0.3,
            min_position=0.02,
            kelly_fraction=0.25,
            default_position=0.15,
            min_trades=20,
        )
        assert config.max_position == 0.3
        assert config.min_position == 0.02
        assert config.kelly_fraction == 0.25


class TestKellyPositionSizer:
    def test_calculate_basic(self):
        """基本凯利公式计算"""
        sizer = KellyPositionSizer()
        # 胜率 60%, 盈亏比 2:1
        # f* = (2*0.6 - 0.4) / 2 = 0.4
        # 半凯利: 0.4 * 0.5 = 0.2
        position = sizer.calculate(win_rate=0.6, profit_loss_ratio=2.0)
        assert position == pytest.approx(0.2)

    def test_calculate_high_edge(self):
        """高优势情况，受最大仓位限制"""
        sizer = KellyPositionSizer()
        # 胜率 80%, 盈亏比 3:1
        # f* = (3*0.8 - 0.2) / 3 = 0.733
        # 半凯利: 0.733 * 0.5 = 0.367
        # 受限于 max_position = 0.25
        position = sizer.calculate(win_rate=0.8, profit_loss_ratio=3.0)
        assert position == 0.25

    def test_calculate_low_edge(self):
        """低优势情况，受最小仓位限制"""
        sizer = KellyPositionSizer()
        # 胜率 40%, 盈亏比 1:1
        # f* = (1*0.4 - 0.6) / 1 = -0.2 (负值)
        # 返回最小仓位
        position = sizer.calculate(win_rate=0.4, profit_loss_ratio=1.0)
        assert position == 0.05

    def test_calculate_zero_inputs(self):
        """零输入返回默认仓位"""
        sizer = KellyPositionSizer()
        assert sizer.calculate(win_rate=0, profit_loss_ratio=2.0) == 0.1
        assert sizer.calculate(win_rate=0.6, profit_loss_ratio=0) == 0.1

    def test_calculate_from_returns_insufficient_data(self):
        """数据不足返回默认仓位"""
        sizer = KellyPositionSizer()
        returns = [0.1, 0.05, -0.03]  # 只有 3 笔交易
        position = sizer.calculate_from_returns(returns)
        assert position == 0.1

    def test_calculate_from_returns_normal(self):
        """从收益率序列计算仓位"""
        sizer = KellyPositionSizer()
        # 10 笔交易：6 盈 4 亏
        # 胜率: 0.6
        # 平均盈利: 0.1, 平均亏损: 0.05
        # 盈亏比: 2.0
        returns = [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, -0.05, -0.05, -0.05, -0.05]
        position = sizer.calculate_from_returns(returns)
        # f* = (2*0.6 - 0.4) / 2 = 0.4
        # 半凯利: 0.2
        assert position == pytest.approx(0.2)

    def test_calculate_from_returns_all_wins(self):
        """全部盈利返回默认仓位（无法计算盈亏比）"""
        sizer = KellyPositionSizer()
        returns = [0.1] * 15
        position = sizer.calculate_from_returns(returns)
        assert position == 0.1

    def test_calculate_from_returns_all_losses(self):
        """全部亏损返回默认仓位"""
        sizer = KellyPositionSizer()
        returns = [-0.05] * 15
        position = sizer.calculate_from_returns(returns)
        assert position == 0.1

    def test_custom_config_affects_calculation(self):
        """自定义配置影响计算结果"""
        config = KellyConfig(
            max_position=0.5,
            min_position=0.01,
            kelly_fraction=1.0,  # 全凯利
            default_position=0.2,
        )
        sizer = KellyPositionSizer(config)

        # 胜率 60%, 盈亏比 2:1
        # f* = 0.4
        # 全凯利: 0.4
        position = sizer.calculate(win_rate=0.6, profit_loss_ratio=2.0)
        assert position == pytest.approx(0.4)
