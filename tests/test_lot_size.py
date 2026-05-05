from __future__ import annotations

from mytrading.portfolio.lot_size import resolve_sell_shares


def test_resolve_sell_shares_handles_full_exit() -> None:
    assert resolve_sell_shares(1200, 1.0) == 1200


def test_resolve_sell_shares_rounds_to_board_lot() -> None:
    assert resolve_sell_shares(1300, 0.5) == 600
    assert resolve_sell_shares(100, 0.5) == 100


def test_resolve_sell_shares_rejects_non_positive_ratio() -> None:
    assert resolve_sell_shares(1200, 0.0) == 0
    assert resolve_sell_shares(1200, -1.0) == 0
