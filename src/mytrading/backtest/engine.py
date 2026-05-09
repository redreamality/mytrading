# ABOUTME: 回测引擎编排器，协调交易、信号、记录子模块逐日模拟交易并生成回测结果。
"""回测引擎模块 — 提供股票策略回测功能。"""
from __future__ import annotations

import logging
from datetime import date, datetime

import pandas as pd
from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.daily_recorder import build_daily_record, get_portfolio_value, liquidate_positions
from mytrading.backtest.engine_pending import (
    execute_pending_buys, execute_pending_sells,
    execute_same_day_close, liquidate_halts,
)
from mytrading.backtest.engine_setup import empty_result, make_portfolio, parse_date
from mytrading.backtest.engine_trading import execute_sell
from mytrading.backtest.exit_rules import ExitDecision, check_should_sell
from mytrading.backtest.metrics import compute_metrics
from mytrading.backtest.models import (  # noqa: F401 — re-export
    BacktestConfig, BacktestMetrics, BacktestResult, DailyRecord, Position, Trade,
)
from mytrading.backtest.price_limit import is_limit_down, is_limit_up
from mytrading.backtest.signal_cache import (
    build_signal_index, filter_by_date, normalize_input_dates, rank_picks_by_score,
)
from mytrading.portfolio import Portfolio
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
        self._portfolio = make_portfolio(self.config, self.cost_calculator, self.position_sizer)

    @property
    def portfolio(self) -> Portfolio:
        return self._portfolio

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

    def _collect_pending_sells(self, pending, data, current_date, strategy):
        for pos in self.positions:
            if pos.code not in data:
                continue
            hist = filter_by_date(data[pos.code], current_date, "le")
            if hist.empty:
                continue
            decision = check_should_sell(
                strategy, pos, hist.iloc[-1], hist, current_date, self.config,
            )
            if not decision.should_exit:
                continue
            if self.config.enable_price_limits and is_limit_down(pos.code, hist):
                continue
            pending.append((pos, decision))

    def _collect_pending_buys(self, pending, data, current_date, strategy, date_to_codes):
        if len(self.positions) + len(pending) >= self.config.max_positions:
            return
        picks = (date_to_codes.get(current_date, [])
                 if date_to_codes is not None
                 else strategy.select(pd.Timestamp(current_date), data))
        if len(picks) > self.config.max_positions:
            picks = rank_picks_by_score(picks, data, current_date, strategy)
        for code in picks:
            if len(self.positions) + len(pending) >= self.config.max_positions:
                break
            if code in data:
                hist = filter_by_date(data[code], current_date, "le")
                if hist.empty:
                    continue
                if self.config.enable_price_limits and is_limit_up(code, hist):
                    continue
                pending.append((code, current_date))

    def run(
        self, strategy: StrategyBase, data: dict[str, pd.DataFrame],
        start_date: str, end_date: str,
    ) -> BacktestResult:
        start, end = parse_date(start_date), parse_date(end_date)
        data = normalize_input_dates(data)

        all_dates: set[date] = set()
        for df in data.values():
            for d in df["date"]:
                all_dates.add(pd.Timestamp(d).date() if not isinstance(d, date) else
                              (d.date() if isinstance(d, (pd.Timestamp, datetime)) else d))
        trading_days = sorted(d for d in all_dates if start <= d <= end)

        if not trading_days:
            logger.warning("No trading days in the specified period")
            return empty_result(strategy.name, start_date, end_date, self.config)

        self.capital = self.config.initial_capital
        self.positions, self.trades, self.equity_curve = [], [], []
        self._stop_loss_map = {}
        self._portfolio = make_portfolio(self.config, self.cost_calculator, self.position_sizer)
        daily_records: list[DailyRecord] = []
        trades_before = 0
        # 记录初始净值，让 metrics.total_return 反映真实账户回报
        self.equity_curve.append((str(trading_days[0]) + " start", self.config.initial_capital))

        date_to_codes = build_signal_index(strategy, data, trading_days)
        pending_buys: list[tuple[str, date]] = []
        pending_sells: list[tuple[Position, ExitDecision]] = []

        for i, current_date in enumerate(trading_days):
            is_last = i == len(trading_days) - 1

            # A. 强平长期停牌持仓
            self.capital = liquidate_halts(
                self.positions, data, current_date, **self._sell_ctx(),
            )

            if self.config.next_open_execution:
                # B. 执行上日决策的 pending（用今日开盘价 — 消除 lookahead）
                self.capital = execute_pending_sells(
                    pending_sells, self.positions, data, current_date, **self._sell_ctx(),
                )
                self.capital = execute_pending_buys(
                    pending_buys, data, current_date, strategy,
                    self.config.max_positions, **self._trading_ctx(),
                )
                pending_sells, pending_buys = [], []

                # C. 今日决策（不立即成交，最后一日跳过 — 没有下一开盘）
                if not is_last:
                    self._collect_pending_sells(
                        pending_sells, data, current_date, strategy,
                    )
                    self._collect_pending_buys(
                        pending_buys, data, current_date, strategy, date_to_codes,
                    )
            else:
                self.capital = execute_same_day_close(
                    self, current_date, data, strategy, date_to_codes,
                )

            # D. 更新 portfolio & equity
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
        # 清仓后追加最终净值，让 total_return 反映清仓后的真实现金
        self.equity_curve.append((str(final_date) + " final", self.capital))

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
