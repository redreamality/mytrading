"""
技术指标库

提供股票技术分析所需的各类指标计算函数。
"""
from __future__ import annotations

from mytrading.indicators.rsv import compute_rsv
from mytrading.indicators.kdj import compute_kdj, validate_kdj_oversold
from mytrading.indicators.bbi import compute_bbi, bbi_deriv_uptrend
from mytrading.indicators.macd import compute_dif, compute_macd
from mytrading.indicators.peaks import find_peaks_in_df
from mytrading.indicators.rsi import compute_rsi
from mytrading.indicators.zx_lines import (
    compute_zx_lines,
    last_valid_ma_cross_up,
    zx_condition_at_positions,
)
from mytrading.indicators.filters import passes_day_constraints_today

__all__ = [
    # RSV
    "compute_rsv",
    # KDJ
    "compute_kdj",
    "validate_kdj_oversold",
    # BBI
    "compute_bbi",
    "bbi_deriv_uptrend",
    # RSI
    "compute_rsi",
    # MACD
    "compute_dif",
    "compute_macd",
    # Peaks
    "find_peaks_in_df",
    # ZX Lines
    "compute_zx_lines",
    "last_valid_ma_cross_up",
    "zx_condition_at_positions",
    # Filters
    "passes_day_constraints_today",
]
