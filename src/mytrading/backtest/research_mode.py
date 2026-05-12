"""Signal-research capacity rules for backtests."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mytrading.backtest.models import BacktestConfig


def ignores_position_limit(config: BacktestConfig) -> bool:
    return config.research_signal_mode or config.max_positions <= 0


def has_position_capacity(
    current_count: int,
    pending_count: int,
    config: BacktestConfig,
) -> bool:
    if ignores_position_limit(config):
        return True
    return current_count + pending_count < config.max_positions


def should_rank_for_capacity(pick_count: int, config: BacktestConfig) -> bool:
    return not ignores_position_limit(config) and pick_count > config.max_positions


def can_cover_buy(total_cost: float, capital: float, config: BacktestConfig) -> bool:
    return config.research_signal_mode or total_cost <= capital


def risk_config_max_positions(config: BacktestConfig) -> int:
    return max(1, config.max_positions)
