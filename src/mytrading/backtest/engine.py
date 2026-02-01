"""
回测引擎模块

提供股票策略回测功能。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

import pandas as pd

from mytrading.backtest.metrics import BacktestMetrics, compute_metrics
from mytrading.backtest.report import generate_json_report, generate_html_report
from mytrading.strategies import StrategyBase


logger = logging.getLogger(__name__)


@dataclass
class Position:
    """持仓"""
    code: str
    buy_date: date
    buy_price: float
    shares: int


@dataclass
class Trade:
    """交易记录"""
    code: str
    buy_date: date
    buy_price: float
    sell_date: date
    sell_price: float
    shares: int
    return_pct: float
    holding_days: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "buy_date": str(self.buy_date),
            "buy_price": self.buy_price,
            "sell_date": str(self.sell_date),
            "sell_price": self.sell_price,
            "shares": self.shares,
            "return": self.return_pct,
            "holding_days": self.holding_days,
        }


@dataclass
class BacktestConfig:
    """回测配置"""
    initial_capital: float = 100000.0  # 初始资金
    max_positions: int = 5  # 最大持仓数
    position_size: float = 0.2  # 单只股票仓位比例
    commission_rate: float = 0.0003  # 佣金费率
    slippage: float = 0.001  # 滑点
    holding_days: int = 5  # 默认持仓天数
    stop_loss: float | None = None  # 止损比例
    take_profit: float | None = None  # 止盈比例


@dataclass
class BacktestResult:
    """回测结果"""
    strategy_name: str
    start_date: str
    end_date: str
    config: BacktestConfig
    metrics: BacktestMetrics
    trades: list[Trade]
    equity_curve: list[tuple[str, float]]


class BacktestEngine:
    """
    回测引擎

    模拟买卖、持仓管理、收益计算。
    """

    def __init__(self, config: BacktestConfig | None = None) -> None:
        self.config = config or BacktestConfig()
        self.capital = self.config.initial_capital
        self.positions: list[Position] = []
        self.trades: list[Trade] = []
        self.equity_curve: list[tuple[str, float]] = []

    def _get_price_with_slippage(self, price: float, is_buy: bool) -> float:
        """计算含滑点的价格"""
        if is_buy:
            return price * (1 + self.config.slippage)
        return price * (1 - self.config.slippage)

    def _calculate_commission(self, amount: float) -> float:
        """计算佣金"""
        return amount * self.config.commission_rate

    def _buy(self, code: str, price: float, current_date: date) -> bool:
        """
        买入股票

        Returns
        -------
        bool
            是否成功买入
        """
        if len(self.positions) >= self.config.max_positions:
            return False

        # 检查是否已持有
        if any(p.code == code for p in self.positions):
            return False

        # 计算买入金额和股数
        buy_amount = self.capital * self.config.position_size
        buy_price = self._get_price_with_slippage(price, is_buy=True)
        shares = int(buy_amount / buy_price / 100) * 100  # 整手买入

        if shares <= 0:
            return False

        actual_cost = shares * buy_price
        commission = self._calculate_commission(actual_cost)
        total_cost = actual_cost + commission

        if total_cost > self.capital:
            return False

        self.capital -= total_cost
        self.positions.append(Position(
            code=code,
            buy_date=current_date,
            buy_price=buy_price,
            shares=shares,
        ))
        logger.debug(f"BUY {code} @ {buy_price:.2f} x {shares} on {current_date}")
        return True

    def _sell(self, position: Position, price: float, current_date: date) -> Trade:
        """卖出股票"""
        sell_price = self._get_price_with_slippage(price, is_buy=False)
        sell_amount = position.shares * sell_price
        commission = self._calculate_commission(sell_amount)
        net_amount = sell_amount - commission

        self.capital += net_amount

        return_pct = (sell_price - position.buy_price) / position.buy_price
        holding_days = (current_date - position.buy_date).days

        trade = Trade(
            code=position.code,
            buy_date=position.buy_date,
            buy_price=position.buy_price,
            sell_date=current_date,
            sell_price=sell_price,
            shares=position.shares,
            return_pct=return_pct,
            holding_days=holding_days,
        )
        self.trades.append(trade)
        logger.debug(f"SELL {position.code} @ {sell_price:.2f} return={return_pct:.2%} on {current_date}")
        return trade

    def _get_portfolio_value(self, data: dict[str, pd.DataFrame], current_date: date) -> float:
        """计算当前组合价值"""
        value = self.capital
        for pos in self.positions:
            if pos.code in data:
                df = data[pos.code]
                row = df[df["date"] == current_date]
                if not row.empty:
                    value += pos.shares * float(row.iloc[0]["close"])
                else:
                    # 使用买入价估算
                    value += pos.shares * pos.buy_price
        return value

    def _should_sell(
        self,
        position: Position,
        current_price: float,
        current_date: date,
    ) -> bool:
        """判断是否应该卖出"""
        holding_days = (current_date - position.buy_date).days
        return_pct = (current_price - position.buy_price) / position.buy_price

        # 止损
        if self.config.stop_loss and return_pct <= -self.config.stop_loss:
            return True

        # 止盈
        if self.config.take_profit and return_pct >= self.config.take_profit:
            return True

        # 持仓天数到期
        if holding_days >= self.config.holding_days:
            return True

        return False

    def run(
        self,
        strategy: StrategyBase,
        data: dict[str, pd.DataFrame],
        start_date: str,
        end_date: str,
    ) -> BacktestResult:
        """
        运行回测

        Parameters
        ----------
        strategy : StrategyBase
            选股策略
        data : dict[str, pd.DataFrame]
            股票代码到 K 线数据的映射
        start_date : str
            回测开始日期
        end_date : str
            回测结束日期

        Returns
        -------
        BacktestResult
            回测结果
        """
        # 解析日期
        start = self._parse_date(start_date)
        end = self._parse_date(end_date)

        # 获取所有交易日（统一转换为 datetime.date）
        all_dates: set[date] = set()
        for df in data.values():
            for d in df["date"]:
                if isinstance(d, pd.Timestamp):
                    all_dates.add(d.date())
                elif isinstance(d, datetime):
                    all_dates.add(d.date())
                elif isinstance(d, date):
                    all_dates.add(d)
                else:
                    all_dates.add(pd.Timestamp(d).date())

        trading_days = sorted(d for d in all_dates if start <= d <= end)

        if not trading_days:
            logger.warning("No trading days in the specified period")
            return self._create_empty_result(strategy.name, start_date, end_date)

        # 重置状态
        self.capital = self.config.initial_capital
        self.positions = []
        self.trades = []
        self.equity_curve = []

        # 逐日回测
        for current_date in trading_days:
            ts_date = pd.Timestamp(current_date)

            # 1. 检查是否需要卖出
            positions_to_sell = []
            for pos in self.positions:
                if pos.code in data:
                    df = data[pos.code]
                    row = df[df["date"] == current_date]
                    if not row.empty:
                        current_price = float(row.iloc[0]["close"])
                        if self._should_sell(pos, current_price, current_date):
                            positions_to_sell.append((pos, current_price))

            for pos, price in positions_to_sell:
                self._sell(pos, price, current_date)
                self.positions.remove(pos)

            # 2. 选股并买入
            if len(self.positions) < self.config.max_positions:
                picks = strategy.select(ts_date, data)
                for code in picks:
                    if len(self.positions) >= self.config.max_positions:
                        break
                    if code in data:
                        df = data[code]
                        row = df[df["date"] == current_date]
                        if not row.empty:
                            price = float(row.iloc[0]["close"])
                            self._buy(code, price, current_date)

            # 3. 记录权益
            portfolio_value = self._get_portfolio_value(data, current_date)
            self.equity_curve.append((str(current_date), portfolio_value))

        # 清仓
        final_date = trading_days[-1] if trading_days else end
        for pos in self.positions[:]:
            if pos.code in data:
                df = data[pos.code]
                row = df[df["date"] == final_date]
                if not row.empty:
                    price = float(row.iloc[0]["close"])
                    self._sell(pos, price, final_date)
            self.positions.remove(pos)

        # 计算指标
        trade_returns = [t.return_pct for t in self.trades]
        holding_days = [t.holding_days for t in self.trades]
        equity_values = [e[1] for e in self.equity_curve]
        total_days = len(trading_days)

        metrics = compute_metrics(trade_returns, holding_days, equity_values, total_days)

        return BacktestResult(
            strategy_name=strategy.name,
            start_date=start_date,
            end_date=end_date,
            config=self.config,
            metrics=metrics,
            trades=self.trades,
            equity_curve=self.equity_curve,
        )

    def _parse_date(self, date_str: str) -> date:
        """解析日期字符串"""
        if date_str.lower() == "today":
            return date.today()
        for fmt in ("%Y-%m-%d", "%Y%m%d"):
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue
        raise ValueError(f"Invalid date format: {date_str}")

    def _create_empty_result(
        self,
        strategy_name: str,
        start_date: str,
        end_date: str,
    ) -> BacktestResult:
        """创建空结果"""
        return BacktestResult(
            strategy_name=strategy_name,
            start_date=start_date,
            end_date=end_date,
            config=self.config,
            metrics=BacktestMetrics(
                total_return=0.0,
                annualized_return=0.0,
                win_rate=0.0,
                max_drawdown=0.0,
                sharpe_ratio=0.0,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                avg_return_per_trade=0.0,
                avg_holding_days=0.0,
                profit_factor=0.0,
            ),
            trades=[],
            equity_curve=[],
        )
