# ABOUTME: 回测数据模型，包含 Position、Trade、BacktestConfig、DailyRecord、BacktestResult
# 等核心数据类，定义回测引擎的输入配置与输出结构。
"""
回测引擎 — 数据模型

提供回测所需的数据类定义。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd

from mytrading.backtest.costs import TradingCosts
from mytrading.backtest.metrics import BacktestMetrics
from mytrading.portfolio import RiskConfig
from mytrading.portfolio.holding import ClosedTrade, Holding
from mytrading.position import KellyConfig
from mytrading.stoploss import StopLossCondition


@dataclass
class Position:
    """持仓（保留用于向后兼容）"""
    code: str
    buy_date: date
    buy_price: float
    shares: int
    strategy_name: str = ""
    stop_loss: StopLossCondition | None = None
    profit_runner: StopLossCondition | None = None
    entry_context: dict = field(default_factory=dict)

    @classmethod
    def from_holding(
        cls, holding: Holding,
        stop_loss: StopLossCondition | None = None,
        profit_runner: StopLossCondition | None = None,
    ) -> Position:
        return cls(
            code=holding.code, buy_date=holding.buy_date,
            buy_price=holding.buy_price, shares=holding.shares,
            strategy_name=holding.strategy_name, stop_loss=stop_loss,
            profit_runner=profit_runner, entry_context=holding.entry_context,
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
    exit_reason: str = ""
    strategy_name: str = ""
    signal_family: str | None = None
    factor_hits: list[str] = field(default_factory=list)
    reason_key: str | None = None
    decision_layer: str | None = None
    reason_context: dict[str, Any] = field(default_factory=dict)
    lifecycle_state: dict[str, Any] = field(default_factory=dict)
    buy_signal_date: str | None = None
    sell_decision_date: str | None = None
    initial_stop_price: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code, "buy_date": str(self.buy_date),
            "buy_price": self.buy_price, "sell_date": str(self.sell_date),
            "sell_price": self.sell_price, "shares": self.shares,
            "return": self.return_pct, "holding_days": self.holding_days,
            "exit_reason": self.exit_reason, "strategy_name": self.strategy_name,
            "signal_family": self.signal_family, "factor_hits": self.factor_hits,
            "reason_key": self.reason_key, "decision_layer": self.decision_layer,
            "reason_context": self.reason_context, "lifecycle_state": self.lifecycle_state,
            "buy_signal_date": self.buy_signal_date,
            "sell_decision_date": self.sell_decision_date,
            "initial_stop_price": self.initial_stop_price,
        }

    @classmethod
    def from_closed_trade(cls, closed_trade: ClosedTrade) -> Trade:
        return cls(
            code=closed_trade.code, buy_date=closed_trade.buy_date,
            buy_price=closed_trade.buy_price, sell_date=closed_trade.sell_date,
            sell_price=closed_trade.sell_price, shares=closed_trade.shares,
            return_pct=closed_trade.return_pct,
            holding_days=closed_trade.holding_days,
            exit_reason=closed_trade.exit_reason,
            strategy_name=closed_trade.strategy_name,
        )


@dataclass
class BacktestConfig:
    """回测配置"""
    initial_capital: float = 100000.0
    max_positions: int = 5
    position_size: float = 0.2
    slippage: float = 0.001
    holding_days: int = 5
    stop_loss: float | None = None
    take_profit: float | None = None
    use_kelly: bool = False
    kelly_config: KellyConfig | None = None
    trading_costs: TradingCosts | None = None
    default_stop_loss: StopLossCondition | None = None
    risk_config: RiskConfig | None = None
    # ablation flags — 默认 True 保持新 engine 行为，关闭可还原旧行为做归因实验
    enable_price_limits: bool = True  # False: 涨停照常买、跌停照常卖（不真实但可比）
    next_open_execution: bool = True  # False: T 日 close 成交（lookahead bias 回归）
    use_fixed_position_size: bool = True  # False: capital × pct（几何递减仓位）
    research_signal_mode: bool = False  # True: 不限制持仓数，不因现金不足跳过信号


@dataclass
class DailyRecord:
    """每日记录"""
    date: str
    cash: float
    equity: float
    position_ratio: float
    holdings: list[dict]
    trades_today: list[dict]

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date, "cash": self.cash, "equity": self.equity,
            "position_ratio": self.position_ratio,
            "holdings": self.holdings, "trades_today": self.trades_today,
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
        rows = []
        for rec in self.daily_records:
            for h in rec.holdings:
                rows.append({
                    "date": rec.date, "code": h["code"], "shares": h["shares"],
                    "buy_price": h["buy_price"], "current_price": h["current_price"],
                    "market_value": h["market_value"],
                    "unrealized_pnl": h["unrealized_pnl"],
                    "unrealized_pnl_pct": h["unrealized_pnl_pct"],
                    "weight": h["weight"],
                })
        return pd.DataFrame(rows)

    def get_daily_summary(self) -> pd.DataFrame:
        rows = []
        for rec in self.daily_records:
            rows.append({
                "date": rec.date, "cash": rec.cash, "equity": rec.equity,
                "position_ratio": rec.position_ratio,
                "position_count": len(rec.holdings),
                "trades_count": len(rec.trades_today),
            })
        return pd.DataFrame(rows)

    def get_all_trades(self) -> pd.DataFrame:
        return pd.DataFrame([t.to_dict() for t in self.trades])
