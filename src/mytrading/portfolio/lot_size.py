"""
A 股整手卖出股数计算
"""
from __future__ import annotations


def resolve_sell_shares(total_shares: int, sell_ratio: float) -> int:
    total = int(total_shares)
    if total <= 0:
        return 0

    ratio = max(0.0, min(float(sell_ratio), 1.0))
    if ratio <= 0:
        return 0
    if ratio >= 1.0:
        return total

    rounded = int(total * ratio / 100) * 100
    if rounded <= 0:
        return min(total, 100)
    return min(rounded, total)
