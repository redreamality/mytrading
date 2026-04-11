# ABOUTME: 回测引擎核心模块，包含 BacktestEngine、BacktestConfig、BacktestResult 等核心类，
# 负责逐日模拟交易、持仓管理、买卖信号处理和收益计算。支持信号预计算快速路径。
"""
回测引擎模块

提供股票策略回测功能。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

import pandas as pd

from mytrading.backtest.costs import CostCalculator, TradingCosts
from mytrading.backtest.metrics import BacktestMetrics, compute_metrics
from mytrading.backtest.report import generate_json_report, generate_html_report
from mytrading.portfolio import Portfolio, RiskConfig, RiskManager
from mytrading.portfolio.holding import ClosedTrade, Holding
from mytrading.position import KellyConfig, KellyPositionSizer
from mytrading.stoploss import PositionInfo, StopLossCondition
from mytrading.strategies import StrategyBase


logger = logging.getLogger(__name__)


@dataclass
class Position:
    """持仓（保留用于向后兼容）"""
    code: str
    buy_date: date
    buy_price: float
    shares: int
    strategy_name: str = ""  # 策略名称
    stop_loss: StopLossCondition | None = None  # 止损条件
    profit_runner: StopLossCondition | None = None  # 放飞条件
    entry_context: dict = field(default_factory=dict)  # 买入上下文

    @classmethod
    def from_holding(
        cls,
        holding: Holding,
        stop_loss: StopLossCondition | None = None,
        profit_runner: StopLossCondition | None = None,
    ) -> Position:
        """从 Holding 创建 Position"""
        return cls(
            code=holding.code,
            buy_date=holding.buy_date,
            buy_price=holding.buy_price,
            shares=holding.shares,
            strategy_name=holding.strategy_name,
            stop_loss=stop_loss,
            profit_runner=profit_runner,
            entry_context=holding.entry_context,
        )


@dataclass
class Trade:
    """交易记录（保留用于向后兼容）"""
    code: str
    buy_date: date
    buy_price: float
    sell_date: date
    sell_price: float
    shares: int
    return_pct: float
    holding_days: int
    exit_reason: str = ""  # 退出原因
    strategy_name: str = ""  # 策略名称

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
            "exit_reason": self.exit_reason,
            "strategy_name": self.strategy_name,
        }

    @classmethod
    def from_closed_trade(cls, closed_trade: ClosedTrade) -> Trade:
        """从 ClosedTrade 创建 Trade"""
        return cls(
            code=closed_trade.code,
            buy_date=closed_trade.buy_date,
            buy_price=closed_trade.buy_price,
            sell_date=closed_trade.sell_date,
            sell_price=closed_trade.sell_price,
            shares=closed_trade.shares,
            return_pct=closed_trade.return_pct,
            holding_days=closed_trade.holding_days,
            exit_reason=closed_trade.exit_reason,
            strategy_name=closed_trade.strategy_name,
        )


@dataclass
class BacktestConfig:
    """回测配置"""
    initial_capital: float = 100000.0  # 初始资金
    max_positions: int = 5  # 最大持仓数
    position_size: float = 0.2  # 单只股票仓位比例（use_kelly=False 时使用）
    slippage: float = 0.001  # 滑点
    holding_days: int = 5  # 默认持仓天数（无策略止损时使用）
    stop_loss: float | None = None  # 默认止损比例（无策略止损时使用）
    take_profit: float | None = None  # 止盈比例
    # 新增配置
    use_kelly: bool = False  # 是否使用凯利公式计算仓位
    kelly_config: KellyConfig | None = None  # 凯利公式配置
    trading_costs: TradingCosts | None = None  # 交易费用配置
    default_stop_loss: StopLossCondition | None = None  # 默认止损条件
    risk_config: RiskConfig | None = None  # 风险控制配置


@dataclass
class DailyRecord:
    """每日记录"""
    date: str
    cash: float
    equity: float
    position_ratio: float  # 总仓位比例
    holdings: list[dict]   # 持仓列表
    trades_today: list[dict]  # 当日交易

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "cash": self.cash,
            "equity": self.equity,
            "position_ratio": self.position_ratio,
            "holdings": self.holdings,
            "trades_today": self.trades_today,
        }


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
    daily_records: list[DailyRecord] = field(default_factory=list)

    def get_daily_holdings(self) -> pd.DataFrame:
        """获取每日持仓 DataFrame"""
        rows = []
        for record in self.daily_records:
            for h in record.holdings:
                rows.append({
                    "date": record.date,
                    "code": h["code"],
                    "shares": h["shares"],
                    "buy_price": h["buy_price"],
                    "current_price": h["current_price"],
                    "market_value": h["market_value"],
                    "unrealized_pnl": h["unrealized_pnl"],
                    "unrealized_pnl_pct": h["unrealized_pnl_pct"],
                    "weight": h["weight"],
                })
        return pd.DataFrame(rows)

    def get_daily_summary(self) -> pd.DataFrame:
        """获取每日汇总 DataFrame"""
        rows = []
        for record in self.daily_records:
            rows.append({
                "date": record.date,
                "cash": record.cash,
                "equity": record.equity,
                "position_ratio": record.position_ratio,
                "position_count": len(record.holdings),
                "trades_count": len(record.trades_today),
            })
        return pd.DataFrame(rows)

    def get_all_trades(self) -> pd.DataFrame:
        """获取所有交易 DataFrame"""
        return pd.DataFrame([t.to_dict() for t in self.trades])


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
        # 新增：费用计算器和仓位计算器
        self.cost_calculator = CostCalculator(self.config.trading_costs)
        self.position_sizer = KellyPositionSizer(self.config.kelly_config)
        # 策略历史交易记录（用于凯利计算）
        self.strategy_trades: dict[str, list[float]] = {}
        # 止损条件映射（code -> StopLossCondition）
        self._stop_loss_map: dict[str, StopLossCondition | None] = {}

        # 创建风险管理器
        risk_config = self.config.risk_config or RiskConfig(
            max_positions=self.config.max_positions,
            max_position_weight=self.config.position_size,
        )
        risk_manager = RiskManager(
            config=risk_config,
            position_sizer=self.position_sizer,
        )

        # 创建 Portfolio
        self._portfolio = Portfolio(
            initial_cash=self.config.initial_capital,
            cost_calculator=self.cost_calculator,
            risk_manager=risk_manager,
        )

    @property
    def portfolio(self) -> Portfolio:
        """获取投资组合实例"""
        return self._portfolio

    def _get_price_with_slippage(self, price: float, is_buy: bool) -> float:
        """计算含滑点的价格"""
        if is_buy:
            return price * (1 + self.config.slippage)
        return price * (1 - self.config.slippage)

    def _get_position_size(self, strategy: StrategyBase) -> float:
        """获取仓位比例"""
        if not self.config.use_kelly:
            return self.config.position_size

        history = self.strategy_trades.get(strategy.name, [])
        return self.position_sizer.calculate_from_returns(history)

    def _buy(
        self,
        code: str,
        price: float,
        current_date: date,
        strategy: StrategyBase,
        hist: pd.DataFrame,
    ) -> bool:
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
        position_size = self._get_position_size(strategy)
        buy_amount = self.capital * position_size
        buy_price = self._get_price_with_slippage(price, is_buy=True)
        shares = int(buy_amount / buy_price / 100) * 100  # 整手买入

        if shares <= 0:
            return False

        actual_cost = shares * buy_price
        commission = self.cost_calculator.calculate_buy_cost(actual_cost)
        total_cost = actual_cost + commission

        if total_cost > self.capital:
            return False

        # 获取止损条件和买入上下文
        stop_loss = strategy.get_stop_loss() or self.config.default_stop_loss
        profit_runner = strategy.get_profit_runner()
        entry_context = strategy.get_entry_context(hist)

        self.capital -= total_cost
        self.positions.append(Position(
            code=code,
            buy_date=current_date,
            buy_price=buy_price,
            shares=shares,
            strategy_name=strategy.name,
            stop_loss=stop_loss,
            profit_runner=profit_runner,
            entry_context=entry_context,
        ))

        # 同步到 Portfolio（跳过风险检查，因为已在上面检查过）
        self._portfolio.open_position(
            code=code,
            buy_date=current_date,
            buy_price=buy_price,
            shares=shares,
            entry_context=entry_context,
            strategy_name=strategy.name,
            skip_risk_check=True,
        )
        self._stop_loss_map[code] = stop_loss

        logger.debug(f"BUY {code} @ {buy_price:.2f} x {shares} on {current_date}")
        return True

    def _sell(
        self,
        position: Position,
        price: float,
        current_date: date,
        exit_reason: str = "",
        sell_ratio: float = 1.0,
    ) -> tuple[Trade, bool]:
        """卖出股票"""
        sell_ratio = float(sell_ratio)
        if sell_ratio <= 0:
            sell_ratio = 1.0
        if sell_ratio > 1:
            sell_ratio = 1.0

        if sell_ratio >= 1.0:
            sell_shares = position.shares
        else:
            # A 股按整手卖出，减仓默认近似一半（向下取整）
            if position.shares >= 200:
                sell_shares = (position.shares // 200) * 100
            else:
                sell_shares = position.shares
        sell_shares = max(1, min(sell_shares, position.shares))
        is_full_exit = sell_shares >= position.shares

        sell_price = self._get_price_with_slippage(price, is_buy=False)
        sell_amount = sell_shares * sell_price
        commission = self.cost_calculator.calculate_sell_cost(sell_amount)
        net_amount = sell_amount - commission

        self.capital += net_amount

        # 计算收益率时考虑买入费用
        buy_cost = self.cost_calculator.calculate_buy_cost(sell_shares * position.buy_price)
        total_buy_cost = sell_shares * position.buy_price + buy_cost
        return_pct = (net_amount - total_buy_cost) / total_buy_cost

        holding_days = (current_date - position.buy_date).days

        trade = Trade(
            code=position.code,
            buy_date=position.buy_date,
            buy_price=position.buy_price,
            sell_date=current_date,
            sell_price=sell_price,
            shares=sell_shares,
            return_pct=return_pct,
            holding_days=holding_days,
            exit_reason=exit_reason,
            strategy_name=position.strategy_name,
        )
        self.trades.append(trade)

        # 同步到 Portfolio
        self._portfolio.close_position(
            code=position.code,
            sell_date=current_date,
            sell_price=sell_price,
            exit_reason=exit_reason,
            shares=sell_shares,
        )
        if is_full_exit:
            self._stop_loss_map.pop(position.code, None)

        # 记录策略交易历史（用于凯利计算）
        if position.strategy_name:
            if position.strategy_name not in self.strategy_trades:
                self.strategy_trades[position.strategy_name] = []
            self.strategy_trades[position.strategy_name].append(return_pct)

        if is_full_exit:
            logger.debug(
                f"SELL {position.code} @ {sell_price:.2f} x {sell_shares} "
                f"return={return_pct:.2%} reason={exit_reason} on {current_date}"
            )
        else:
            position.shares -= sell_shares
            logger.debug(
                f"REDUCE {position.code} @ {sell_price:.2f} x {sell_shares} "
                f"remain={position.shares} reason={exit_reason} on {current_date}"
            )
        return trade, is_full_exit

    def _filter_by_date(
        self, df: pd.DataFrame, target_date: date, op: str = "le"
    ) -> pd.DataFrame:
        """
        按日期过滤 DataFrame，兼容 datetime.date 和 datetime64 两种格式

        Parameters
        ----------
        df : pd.DataFrame
            数据
        target_date : date
            目标日期
        op : str
            比较操作符: "le" (<=), "eq" (==)
        """
        if df.empty:
            return df

        date_col = df["date"]
        ts = pd.Timestamp(target_date)

        if pd.api.types.is_datetime64_any_dtype(date_col):
            if op == "le":
                return df[date_col <= ts]
            return df[date_col == ts]

        # object dtype：兼容 datetime.date 与 str
        sample = date_col.dropna().iloc[0] if date_col.notna().any() else None
        if isinstance(sample, str):
            converted = pd.to_datetime(date_col, errors="coerce").dt.normalize()
            if op == "le":
                return df[converted <= ts]
            return df[converted == ts]

        if op == "le":
            return df[date_col <= target_date]
        return df[date_col == target_date]

    @staticmethod
    def _normalize_input_dates(data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        将输入数据中的 date 列统一为 datetime64[ns]（午夜），提升比较稳定性。
        """
        normalized: dict[str, pd.DataFrame] = {}
        for code, df in data.items():
            if "date" not in df.columns:
                normalized[code] = df
                continue
            out = df.copy()
            out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.normalize()
            out = out.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
            normalized[code] = out
        return normalized

    def _get_portfolio_value(self, data: dict[str, pd.DataFrame], current_date: date) -> float:
        """计算当前组合价值"""
        value = self.capital
        for pos in self.positions:
            if pos.code in data:
                df = data[pos.code]
                row = self._filter_by_date(df, current_date, "eq")
                if not row.empty:
                    value += pos.shares * float(row.iloc[0]["close"])
                else:
                    # 使用买入价估算
                    value += pos.shares * pos.buy_price
        return value

    def _should_sell(
        self,
        strategy: StrategyBase,
        position: Position,
        current_bar: pd.Series,
        history: pd.DataFrame,
        current_date: date,
    ) -> tuple[bool, str, float]:
        """
        判断是否应该卖出

        Returns
        -------
        tuple[bool, str]
            (是否卖出, 退出原因)
        """
        current_price = current_bar["close"]
        holding_days = (current_date - position.buy_date).days
        return_pct = (current_price - position.buy_price) / position.buy_price
        position_info = PositionInfo(
            code=position.code,
            buy_date=position.buy_date,
            buy_price=position.buy_price,
            shares=position.shares,
            entry_context=position.entry_context,
        )

        # 1. 策略级止损条件
        if position.stop_loss:
            should_exit, reason = position.stop_loss.should_exit(
                position_info, current_bar, history
            )
            if should_exit:
                return True, reason, 1.0

        # 2. 配置级止损（兜底）
        if self.config.stop_loss and return_pct <= -self.config.stop_loss:
            return True, f"配置止损: {return_pct:.2%}", 1.0

        # 3. 策略主动卖出信号
        signal = strategy.get_sell_signal(position_info, current_bar, history)
        sell_ratio = 1.0
        if isinstance(signal, tuple) and len(signal) == 3:
            should_exit, reason, sell_ratio = signal
        else:
            should_exit, reason = signal
        if should_exit:
            sell_ratio = float(sell_ratio)
            if sell_ratio <= 0:
                return False, "", 0.0
            if sell_ratio > 1:
                sell_ratio = 1.0
            return True, reason, sell_ratio

        # 4. 放飞止盈（利润奔跑后按回撤退出）
        if position.profit_runner:
            should_exit, reason = position.profit_runner.should_exit(
                position_info, current_bar, history
            )
            if should_exit:
                return True, reason, 1.0

        # 5. 固定比例止盈
        if self.config.take_profit and return_pct >= self.config.take_profit:
            return True, f"止盈: {return_pct:.2%}", 1.0

        # 6. 持仓天数到期（仅当无策略止损和无放飞条件时使用）
        if (not position.stop_loss and not position.profit_runner) and holding_days >= self.config.holding_days:
            return True, f"持仓到期: {holding_days}天", 1.0

        return False, "", 0.0

    def run(
        self,
        strategy: StrategyBase,
        data: dict[str, pd.DataFrame],
        start_date: str,
        end_date: str,
    ) -> BacktestResult:
        """
        运行回测

        如果策略实现了 ``precompute_signals()`` 方法并返回非 None 信号表，
        引擎会使用快速路径：将信号表转换为 ``date -> list[code]`` 索引，
        逐日回测时直接查表替代调用 ``select()``。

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
        data = self._normalize_input_dates(data)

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
        self._stop_loss_map = {}
        daily_records: list[DailyRecord] = []
        trades_before_today = 0  # 用于追踪当日新增交易

        # 重置 Portfolio
        risk_config = self.config.risk_config or RiskConfig(
            max_positions=self.config.max_positions,
            max_position_weight=self.config.position_size,
        )
        risk_manager = RiskManager(
            config=risk_config,
            position_sizer=self.position_sizer,
        )
        self._portfolio = Portfolio(
            initial_cash=self.config.initial_capital,
            cost_calculator=self.cost_calculator,
            risk_manager=risk_manager,
        )

        # 尝试预计算信号（快速路径）
        signal_table = strategy.precompute_signals(data, trading_days)
        if signal_table is not None:
            # 转换为 date -> list[code] 索引
            date_to_codes: dict[date, list[str]] = {}
            for code, dates in signal_table.items():
                for d in dates:
                    date_to_codes.setdefault(d, []).append(code)

        # 逐日回测
        for current_date in trading_days:
            ts_date = pd.Timestamp(current_date)

            # 1. 检查是否需要卖出
            positions_to_sell = []
            positions_to_sell = []
            for pos in self.positions:
                if pos.code in data:
                    df = data[pos.code]
                    hist = self._filter_by_date(df, current_date, "le")
                    if hist.empty:
                        continue
                    current_bar = hist.iloc[-1]
                    should_sell, reason, ratio = self._should_sell(
                        strategy,
                        pos,
                        current_bar,
                        hist,
                        current_date,
                    )
                    if should_sell:
                        positions_to_sell.append((pos, float(current_bar["close"]), reason, ratio))

            for pos, price, reason, ratio in positions_to_sell:
                _, is_full_exit = self._sell(pos, price, current_date, reason, sell_ratio=ratio)
                if is_full_exit and pos in self.positions:
                    self.positions.remove(pos)

            # 2. 选股并买入
            if len(self.positions) < self.config.max_positions:
                if signal_table is not None:
                    picks = date_to_codes.get(current_date, [])
                else:
                    picks = strategy.select(ts_date, data)
                for code in picks:
                    if len(self.positions) >= self.config.max_positions:
                        break
                    if code in data:
                        df = data[code]
                        hist = self._filter_by_date(df, current_date, "le")
                        if not hist.empty:
                            price = float(hist.iloc[-1]["close"])
                            self._buy(code, price, current_date, strategy, hist)

            # 3. 更新 Portfolio 价格并记录权益
            prices = {}
            for pos in self.positions:
                if pos.code in data:
                    df = data[pos.code]
                    row = self._filter_by_date(df, current_date, "eq")
                    if not row.empty:
                        prices[pos.code] = float(row.iloc[0]["close"])
            self._portfolio.update_prices(prices)
            self._portfolio.take_snapshot(current_date)

            portfolio_value = self._get_portfolio_value(data, current_date)
            self.equity_curve.append((str(current_date), portfolio_value))

            # 4. 记录每日数据
            holdings_info = []
            for pos in self.positions:
                current_price = prices.get(pos.code, pos.buy_price)
                market_value = pos.shares * current_price
                unrealized_pnl = market_value - pos.shares * pos.buy_price
                unrealized_pnl_pct = (current_price - pos.buy_price) / pos.buy_price if pos.buy_price > 0 else 0
                weight = market_value / portfolio_value if portfolio_value > 0 else 0
                holdings_info.append({
                    "code": pos.code,
                    "shares": pos.shares,
                    "buy_date": str(pos.buy_date),
                    "buy_price": pos.buy_price,
                    "current_price": current_price,
                    "market_value": market_value,
                    "unrealized_pnl": unrealized_pnl,
                    "unrealized_pnl_pct": unrealized_pnl_pct,
                    "weight": weight,
                })

            # 当日交易
            trades_today = [t.to_dict() for t in self.trades[trades_before_today:]]
            trades_before_today = len(self.trades)

            position_ratio = (portfolio_value - self.capital) / portfolio_value if portfolio_value > 0 else 0
            daily_records.append(DailyRecord(
                date=str(current_date),
                cash=self.capital,
                equity=portfolio_value,
                position_ratio=position_ratio,
                holdings=holdings_info,
                trades_today=trades_today,
            ))

        # 清仓
        final_date = trading_days[-1] if trading_days else end
        for pos in self.positions[:]:
            if pos.code in data:
                df = data[pos.code]
                row = self._filter_by_date(df, final_date, "eq")
                if not row.empty:
                    price = float(row.iloc[0]["close"])
                    _, is_full_exit = self._sell(pos, price, final_date, "回测结束清仓", sell_ratio=1.0)
                    if is_full_exit and pos in self.positions:
                        self.positions.remove(pos)
            elif pos in self.positions:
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
            daily_records=daily_records,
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
