"""
回测指标计算模块
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass
class BacktestMetrics:
    """回测指标"""
    total_return: float  # 总收益率
    annualized_return: float  # 年化收益率
    win_rate: float  # 胜率
    max_drawdown: float  # 最大回撤
    sharpe_ratio: float  # 夏普比率
    total_trades: int  # 总交易次数
    winning_trades: int  # 盈利交易次数
    losing_trades: int  # 亏损交易次数
    avg_return_per_trade: float  # 平均每笔收益率
    avg_holding_days: float  # 平均持仓天数
    profit_factor: float  # 盈亏比


def calculate_total_return(returns: Sequence[float]) -> float:
    """
    计算总收益率

    Parameters
    ----------
    returns : Sequence[float]
        每笔交易的收益率序列

    Returns
    -------
    float
        总收益率（累乘）
    """
    if not returns:
        return 0.0
    cumulative = 1.0
    for r in returns:
        cumulative *= (1 + r)
    return cumulative - 1


def calculate_annualized_return(total_return: float, days: int) -> float:
    """
    计算年化收益率

    Parameters
    ----------
    total_return : float
        总收益率
    days : int
        总交易天数

    Returns
    -------
    float
        年化收益率
    """
    if days <= 0:
        return 0.0
    years = days / 252  # 假设每年 252 个交易日
    if years <= 0:
        return 0.0
    return (1 + total_return) ** (1 / years) - 1


def calculate_win_rate(returns: Sequence[float]) -> float:
    """
    计算胜率

    Parameters
    ----------
    returns : Sequence[float]
        每笔交易的收益率序列

    Returns
    -------
    float
        胜率 (0-1)
    """
    if not returns:
        return 0.0
    wins = sum(1 for r in returns if r > 0)
    return wins / len(returns)


def calculate_max_drawdown(equity_curve: Sequence[float]) -> float:
    """
    计算最大回撤

    Parameters
    ----------
    equity_curve : Sequence[float]
        权益曲线（净值序列）

    Returns
    -------
    float
        最大回撤（正数，如 0.2 表示 20% 回撤）
    """
    if not equity_curve or len(equity_curve) < 2:
        return 0.0

    arr = np.array(equity_curve)
    peak = np.maximum.accumulate(arr)
    drawdown = (peak - arr) / peak
    return float(np.max(drawdown))


def calculate_sharpe_ratio(
    returns: Sequence[float],
    risk_free_rate: float = 0.03,
    periods_per_year: int = 252,
) -> float:
    """
    计算夏普比率

    Parameters
    ----------
    returns : Sequence[float]
        每期收益率序列
    risk_free_rate : float
        年化无风险利率
    periods_per_year : int
        每年的周期数

    Returns
    -------
    float
        夏普比率
    """
    if not returns or len(returns) < 2:
        return 0.0

    arr = np.array(returns)
    mean_return = np.mean(arr)
    std_return = np.std(arr, ddof=1)

    if std_return == 0:
        return 0.0

    # 转换为年化
    rf_per_period = risk_free_rate / periods_per_year
    excess_return = mean_return - rf_per_period
    annualized_excess = excess_return * periods_per_year
    annualized_std = std_return * np.sqrt(periods_per_year)

    return annualized_excess / annualized_std


def calculate_profit_factor(returns: Sequence[float]) -> float:
    """
    计算盈亏比

    Parameters
    ----------
    returns : Sequence[float]
        每笔交易的收益率序列

    Returns
    -------
    float
        盈亏比（总盈利 / 总亏损）
    """
    if not returns:
        return 0.0

    gross_profit = sum(r for r in returns if r > 0)
    gross_loss = abs(sum(r for r in returns if r < 0))

    if gross_loss == 0:
        return float("inf") if gross_profit > 0 else 0.0

    return gross_profit / gross_loss


def compute_metrics(
    trade_returns: Sequence[float],
    holding_days: Sequence[int],
    equity_curve: Sequence[float],
    total_days: int,
) -> BacktestMetrics:
    """
    计算完整的回测指标

    Parameters
    ----------
    trade_returns : Sequence[float]
        每笔交易的收益率
    holding_days : Sequence[int]
        每笔交易的持仓天数
    equity_curve : Sequence[float]
        权益曲线
    total_days : int
        回测总天数

    Returns
    -------
    BacktestMetrics
        回测指标
    """
    total_return = calculate_total_return(trade_returns)
    annualized_return = calculate_annualized_return(total_return, total_days)
    win_rate = calculate_win_rate(trade_returns)
    max_drawdown = calculate_max_drawdown(equity_curve)

    # 计算日收益率用于夏普比率
    if len(equity_curve) >= 2:
        daily_returns = np.diff(equity_curve) / equity_curve[:-1]
        sharpe = calculate_sharpe_ratio(daily_returns.tolist())
    else:
        sharpe = 0.0

    winning_trades = sum(1 for r in trade_returns if r > 0)
    losing_trades = sum(1 for r in trade_returns if r < 0)
    avg_return = float(np.mean(trade_returns)) if trade_returns else 0.0
    avg_days = float(np.mean(holding_days)) if holding_days else 0.0
    profit_factor = calculate_profit_factor(trade_returns)

    return BacktestMetrics(
        total_return=total_return,
        annualized_return=annualized_return,
        win_rate=win_rate,
        max_drawdown=max_drawdown,
        sharpe_ratio=sharpe,
        total_trades=len(trade_returns),
        winning_trades=winning_trades,
        losing_trades=losing_trades,
        avg_return_per_trade=avg_return,
        avg_holding_days=avg_days,
        profit_factor=profit_factor,
    )
