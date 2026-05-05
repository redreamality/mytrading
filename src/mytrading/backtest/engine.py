# ABOUTME: 回测引擎编排器，协调交易、信号、记录子模块逐日模拟交易并生成回测结果。
"""回测引擎模块 — 提供股票策略回测功能。"""
from __future__ import annotations

import logging
from datetime import date, datetime

import pandas as pd
from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.daily_recorder import build_daily_record, get_portfolio_value, liquidate_positions
from mytrading.backtest.engine_trading import execute_buy, execute_sell
from mytrading.backtest.exit_rules import check_should_sell
from mytrading.backtest.metrics import BacktestMetrics, compute_metrics
from mytrading.backtest.models import (  # noqa: F401 — re-export
    BacktestConfig, BacktestResult, DailyRecord, Position, Trade,
)
from mytrading.backtest.signal_cache import build_signal_index, filter_by_date, normalize_input_dates
from mytrading.portfolio import Portfolio, RiskConfig, RiskManager
from mytrading.position import KellyPositionSizer
from mytrading.strategies import StrategyBase

logger = logging.getLogger(__name__)
class BacktestEngine:
    """回测引擎 — 编排器"""

    def __init__(self, config: BacktestConfig | None = None) -> None:
        self.config = config or BacktestConfig()
        self.capital = self.config.initial_capital
        self.positions: list[Position] = []
        self.trades: list[Trade] = []
        self.equity_curve: list[tuple[str, float]] = []
        self.cost_calculator = CostCalculator(self.config.trading_costs)
        self.position_sizer = KellyPositionSizer(self.config.kelly_config)
        self.strategy_trades: dict[str, list[float]] = {}
        self._stop_loss_map: dict = {}
        self._portfolio = self._make_portfolio()

    @property
    def portfolio(self) -> Portfolio:
        return self._portfolio

    def _make_portfolio(self) -> Portfolio:
        risk_config = self.config.risk_config or RiskConfig(
            max_positions=self.config.max_positions,
            max_position_weight=self.config.position_size,
        )
        return Portfolio(
            initial_cash=self.config.initial_capital,
            cost_calculator=self.cost_calculator,
            risk_manager=RiskManager(config=risk_config, position_sizer=self.position_sizer),
        )

    @staticmethod
    def _parse_date(date_str: str) -> date:
        if date_str.lower() == "today":
            return date.today()
        for fmt in ("%Y-%m-%d", "%Y%m%d"):
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue
        raise ValueError(f"Invalid date format: {date_str}")

    def _create_empty_result(self, name: str, start: str, end: str) -> BacktestResult:
        return BacktestResult(
            strategy_name=name, start_date=start, end_date=end,
            config=self.config,
            metrics=BacktestMetrics(
                total_return=0.0, annualized_return=0.0, win_rate=0.0,
                max_drawdown=0.0, sharpe_ratio=0.0, total_trades=0,
                winning_trades=0, losing_trades=0,
                avg_return_per_trade=0.0, avg_holding_days=0.0, profit_factor=0.0,
            ),
            trades=[], equity_curve=[],
        )

    def _trading_ctx(self) -> dict:
        return dict(
            config=self.config, capital=self.capital, positions=self.positions,
            cost_calculator=self.cost_calculator, position_sizer=self.position_sizer,
            strategy_trades=self.strategy_trades, portfolio=self._portfolio,
            stop_loss_map=self._stop_loss_map,
        )

    def _sell_ctx(self) -> dict:
        return dict(
            config=self.config, capital=self.capital, trades=self.trades,
            cost_calculator=self.cost_calculator, portfolio=self._portfolio,
            stop_loss_map=self._stop_loss_map, strategy_trades=self.strategy_trades,
        )

    def run(
        self, strategy: StrategyBase, data: dict[str, pd.DataFrame],
        start_date: str, end_date: str,
    ) -> BacktestResult:
        start, end = self._parse_date(start_date), self._parse_date(end_date)
        data = normalize_input_dates(data)

        all_dates: set[date] = set()
        for df in data.values():
            for d in df["date"]:
                all_dates.add(pd.Timestamp(d).date() if not isinstance(d, date) else
                              (d.date() if isinstance(d, (pd.Timestamp, datetime)) else d))
        trading_days = sorted(d for d in all_dates if start <= d <= end)

        if not trading_days:
            logger.warning("No trading days in the specified period")
            return self._create_empty_result(strategy.name, start_date, end_date)

        self.capital = self.config.initial_capital
        self.positions, self.trades, self.equity_curve = [], [], []
        self._stop_loss_map = {}
        self._portfolio = self._make_portfolio()
        daily_records: list[DailyRecord] = []
        trades_before = 0

        date_to_codes = build_signal_index(strategy, data, trading_days)

        for current_date in trading_days:
            # 1. sell
            to_sell = []
            for pos in self.positions:
                if pos.code not in data:
                    continue
                hist = filter_by_date(data[pos.code], current_date, "le")
                if hist.empty:
                    continue
                decision = check_should_sell(
                    strategy, pos, hist.iloc[-1], hist, current_date, self.config,
                )
                if decision.should_exit:
                    to_sell.append((pos, float(hist.iloc[-1]["close"]), decision))

            for pos, price, decision in to_sell:
                _, is_full, self.capital = execute_sell(
                    pos, price, current_date, decision.reason, decision.sell_ratio,
                    reason_key=decision.reason_key,
                    decision_layer=decision.decision_layer,
                    reason_context=decision.reason_context,
                    **self._sell_ctx(),
                )
                if is_full and pos in self.positions:
                    self.positions.remove(pos)

            # 2. buy
            if len(self.positions) < self.config.max_positions:
                picks = (date_to_codes.get(current_date, [])
                         if date_to_codes is not None
                         else strategy.select(pd.Timestamp(current_date), data))
                for code in picks:
                    if len(self.positions) >= self.config.max_positions:
                        break
                    if code in data:
                        hist = filter_by_date(data[code], current_date, "le")
                        if not hist.empty:
                            _, self.capital = execute_buy(
                                code, float(hist.iloc[-1]["close"]),
                                current_date, strategy, hist, **self._trading_ctx(),
                            )

            # 3. update portfolio & equity
            prices = {}
            for pos in self.positions:
                if pos.code in data:
                    row = filter_by_date(data[pos.code], current_date, "eq")
                    if not row.empty:
                        prices[pos.code] = float(row.iloc[0]["close"])
            self._portfolio.update_prices(prices)
            self._portfolio.take_snapshot(current_date)
            pv = get_portfolio_value(self.capital, self.positions, data, current_date)
            self.equity_curve.append((str(current_date), pv))

            # 4. daily record
            rec, trades_before = build_daily_record(
                current_date, self.capital, self.positions, prices,
                pv, self.trades, trades_before,
            )
            daily_records.append(rec)

        # liquidate
        final_date = trading_days[-1] if trading_days else end
        self.capital = liquidate_positions(
            self.positions, data, final_date,
            config=self.config, capital=self.capital, trades=self.trades,
            cost_calculator=self.cost_calculator, portfolio=self._portfolio,
            stop_loss_map=self._stop_loss_map, strategy_trades=self.strategy_trades,
        )

        metrics = compute_metrics(
            [t.return_pct for t in self.trades],
            [t.holding_days for t in self.trades],
            [e[1] for e in self.equity_curve],
            len(trading_days),
        )
        return BacktestResult(
            strategy_name=strategy.name, start_date=start_date, end_date=end_date,
            config=self.config, metrics=metrics, trades=self.trades,
            equity_curve=self.equity_curve, daily_records=daily_records,
        )
