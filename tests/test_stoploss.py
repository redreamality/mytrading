"""
止损模块测试
"""
from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from mytrading.stoploss import (
    CompositeStopLoss,
    MAStopLoss,
    OpenPriceStopLoss,
    PositionInfo,
    PriceStopLoss,
    S1StopLoss,
    TrailingStopLoss,
    TimeStopLoss,
    build_all_stop_loss,
)


def make_position(
    code: str = "000001",
    buy_date: date = date(2024, 1, 10),
    buy_price: float = 10.0,
    shares: int = 1000,
    entry_low: float = 9.5,
    entry_open: float = 9.8,
) -> PositionInfo:
    """创建测试用持仓"""
    return PositionInfo(
        code=code,
        buy_date=buy_date,
        buy_price=buy_price,
        shares=shares,
        entry_context={"entry_low": entry_low, "entry_open": entry_open},
    )


def make_bar(
    date_val: date = date(2024, 1, 15),
    open_: float = 10.0,
    high: float = 10.5,
    low: float = 9.8,
    close: float = 10.2,
    volume: float = 10000,
) -> pd.Series:
    """创建测试用 K 线"""
    return pd.Series({
        "date": date_val,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


def make_history(n: int = 20, base_price: float = 10.0) -> pd.DataFrame:
    """创建测试用历史数据"""
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({
        "date": dates,
        "open": [base_price] * n,
        "high": [base_price + 0.5] * n,
        "low": [base_price - 0.5] * n,
        "close": [base_price] * n,
        "volume": [10000.0] * n,
    })


class TestPriceStopLoss:
    def test_no_trigger(self):
        """价格未跌破止损线"""
        stop = PriceStopLoss(buffer_pct=0.01, use_close=True)
        position = make_position(entry_low=9.5)
        # 止损价: 9.5 * 0.99 = 9.405
        bar = make_bar(close=9.5)  # 高于止损价
        history = make_history()

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False
        assert reason == ""

    def test_trigger_close(self):
        """收盘价跌破止损线"""
        stop = PriceStopLoss(buffer_pct=0.01, use_close=True)
        position = make_position(entry_low=9.5)
        # 止损价: 9.5 * 0.99 = 9.405
        bar = make_bar(close=9.3)  # 低于止损价
        history = make_history()

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True
        assert "价格止损" in reason

    def test_trigger_intraday(self):
        """盘中最低价跌破止损线"""
        stop = PriceStopLoss(buffer_pct=0.01, use_close=False)
        position = make_position(entry_low=9.5)
        # 止损价: 9.5 * 0.99 = 9.405
        bar = make_bar(low=9.3, close=9.6)  # 最低价低于止损价，但收盘价高于
        history = make_history()

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True

    def test_repr(self):
        stop = PriceStopLoss(buffer_pct=0.02, use_close=False)
        assert "PriceStopLoss" in repr(stop)
        assert "0.02" in repr(stop)


class TestTimeStopLoss:
    def test_no_trigger_within_days(self):
        """持仓天数未到"""
        stop = TimeStopLoss(max_days=3, min_profit=0.0)
        position = make_position(buy_date=date(2024, 1, 10))
        bar = make_bar(date_val=date(2024, 1, 11), close=10.0)  # 持仓 1 天
        history = make_history(n=12)
        history["date"] = pd.date_range("2024-01-01", periods=12, freq="D")

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False

    def test_trigger_time_exceeded(self):
        """持仓天数超过限制且未盈利"""
        stop = TimeStopLoss(max_days=3, min_profit=0.0)
        position = make_position(buy_date=date(2024, 1, 10), buy_price=10.0)
        bar = make_bar(date_val=date(2024, 1, 15), close=9.9)  # 持仓 5 天，亏损
        history = make_history(n=16)
        history["date"] = pd.date_range("2024-01-01", periods=16, freq="D")

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True
        assert "时间止损" in reason

    def test_no_trigger_with_profit(self):
        """持仓天数超过但有盈利"""
        stop = TimeStopLoss(max_days=3, min_profit=0.05)
        position = make_position(buy_date=date(2024, 1, 10), buy_price=10.0)
        bar = make_bar(date_val=date(2024, 1, 15), close=10.6)  # 盈利 6%
        history = make_history(n=16)
        history["date"] = pd.date_range("2024-01-01", periods=16, freq="D")

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False


class TestS1StopLoss:
    def test_no_trigger_normal_volume(self):
        """成交量正常，不触发"""
        stop = S1StopLoss(volume_ratio=2.0, drop_pct=0.03)
        position = make_position()
        bar = make_bar(volume=10000, open_=10.0, close=9.5)  # 跌 5%，但量不够
        history = make_history(n=10)
        history["volume"] = [10000.0] * 10  # MA5 = 10000

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False

    def test_trigger_high_volume_drop(self):
        """放量大阴线触发"""
        stop = S1StopLoss(volume_ratio=2.0, drop_pct=0.03)
        position = make_position()
        bar = make_bar(volume=25000, open_=10.0, close=9.5)  # 量比 2.5x，跌 5%
        history = make_history(n=10)
        history["volume"] = [10000.0] * 10  # MA5 = 10000

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True
        assert "S1出货信号" in reason

    def test_no_trigger_small_drop(self):
        """放量但跌幅不够"""
        stop = S1StopLoss(volume_ratio=2.0, drop_pct=0.03)
        position = make_position()
        bar = make_bar(volume=25000, open_=10.0, close=9.8)  # 量比 2.5x，但只跌 2%
        history = make_history(n=10)
        history["volume"] = [10000.0] * 10

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False


class TestOpenPriceStopLoss:
    def test_no_trigger(self):
        """价格高于开盘价"""
        stop = OpenPriceStopLoss(use_close=True)
        position = make_position(entry_open=9.8)
        bar = make_bar(close=10.0)
        history = make_history()

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False

    def test_trigger(self):
        """价格跌破开盘价"""
        stop = OpenPriceStopLoss(use_close=True)
        position = make_position(entry_open=9.8)
        bar = make_bar(close=9.5)
        history = make_history()

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True
        assert "开盘价止损" in reason


class TestMAStopLoss:
    def test_no_trigger(self):
        """价格高于均线"""
        stop = MAStopLoss(ma_period=5, use_close=True)
        position = make_position()
        bar = make_bar(close=11.0)
        history = make_history(n=10, base_price=10.0)  # MA5 = 10.0

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False

    def test_trigger(self):
        """价格跌破均线"""
        stop = MAStopLoss(ma_period=5, use_close=True)
        position = make_position()
        bar = make_bar(close=9.0)
        history = make_history(n=10, base_price=10.0)  # MA5 = 10.0

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True
        assert "MA5止损" in reason

    def test_insufficient_history(self):
        """历史数据不足"""
        stop = MAStopLoss(ma_period=20, use_close=True)
        position = make_position()
        bar = make_bar(close=9.0)
        history = make_history(n=10)  # 只有 10 条数据

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False


class TestCompositeStopLoss:
    def test_no_trigger(self):
        """所有条件都不触发"""
        stop = CompositeStopLoss([
            PriceStopLoss(buffer_pct=0.01),
            TimeStopLoss(max_days=10),
        ])
        position = make_position(buy_date=date(2024, 1, 10), entry_low=9.5)
        bar = make_bar(date_val=date(2024, 1, 12), close=10.0)
        history = make_history(n=13)
        history["date"] = pd.date_range("2024-01-01", periods=13, freq="D")

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False

    def test_trigger_first_condition(self):
        """第一个条件触发"""
        stop = CompositeStopLoss([
            PriceStopLoss(buffer_pct=0.01),
            TimeStopLoss(max_days=10),
        ])
        position = make_position(entry_low=9.5)
        bar = make_bar(close=9.0)  # 跌破止损价
        history = make_history()

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True
        assert "价格止损" in reason

    def test_trigger_second_condition(self):
        """第二个条件触发"""
        stop = CompositeStopLoss([
            PriceStopLoss(buffer_pct=0.01),
            TimeStopLoss(max_days=3),
        ])
        position = make_position(buy_date=date(2024, 1, 10), entry_low=9.5, buy_price=10.0)
        bar = make_bar(date_val=date(2024, 1, 15), close=9.6)  # 价格未跌破，但时间超过
        history = make_history(n=16)
        history["date"] = pd.date_range("2024-01-01", periods=16, freq="D")

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True
        assert "时间止损" in reason

    def test_repr(self):
        stop = CompositeStopLoss([
            PriceStopLoss(),
            TimeStopLoss(),
        ])
        repr_str = repr(stop)
        assert "CompositeStopLoss" in repr_str
        assert "PriceStopLoss" in repr_str
        assert "TimeStopLoss" in repr_str


class TestTrailingStopLoss:
    def test_no_trigger_before_activation(self):
        stop = TrailingStopLoss(activate_profit=0.05, pullback_pct=0.03, use_close=True)
        position = make_position(buy_date=date(2024, 1, 10), buy_price=10.0)
        bar = make_bar(date_val=date(2024, 1, 12), close=10.1)
        history = make_history(n=13, base_price=9.8)
        history["date"] = pd.date_range("2024-01-01", periods=13, freq="D")
        history["high"] = 10.3
        history.loc[12, "high"] = 10.3

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is False
        assert reason == ""

    def test_trigger_on_pullback(self):
        stop = TrailingStopLoss(activate_profit=0.05, pullback_pct=0.03, use_close=True)
        position = make_position(buy_date=date(2024, 1, 10), buy_price=10.0)
        # 峰值 11.0，回撤线 10.67，当前 10.6 应触发
        bar = make_bar(date_val=date(2024, 1, 15), close=10.6, low=10.5)
        history = make_history(n=16, base_price=10.4)
        history["date"] = pd.date_range("2024-01-01", periods=16, freq="D")
        history.loc[12, "high"] = 11.0
        history.loc[15, "close"] = 10.6
        history.loc[15, "low"] = 10.5

        should_exit, reason = stop.should_exit(position, bar, history)
        assert should_exit is True
        assert "放飞止盈" in reason


class TestBuildAllStopLoss:
    def test_builder_returns_composite(self):
        stop = build_all_stop_loss()
        assert isinstance(stop, CompositeStopLoss)
        assert len(stop.conditions) == 5
        assert any(isinstance(c, PriceStopLoss) for c in stop.conditions)
        assert any(isinstance(c, TimeStopLoss) for c in stop.conditions)
        assert any(isinstance(c, S1StopLoss) for c in stop.conditions)
        assert any(isinstance(c, OpenPriceStopLoss) for c in stop.conditions)
        assert any(isinstance(c, MAStopLoss) for c in stop.conditions)
