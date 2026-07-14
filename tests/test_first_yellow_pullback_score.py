from __future__ import annotations

from types import SimpleNamespace

from mytrading.strategies.first_yellow_pullback_score import score_first_yellow_pullback


def test_score_profiles_change_candidate_priority() -> None:
    mature = _snapshot(days=80, reclaim=2, breach=-0.04, close_gap=0.001)
    clean = _snapshot(days=25, reclaim=0, breach=-0.005, close_gap=0.02)

    assert score_first_yellow_pullback(mature, "duration") > score_first_yellow_pullback(
        clean, "duration"
    )
    assert score_first_yellow_pullback(clean, "reclaim") > score_first_yellow_pullback(
        mature, "reclaim"
    )
    assert score_first_yellow_pullback(clean, "early") > score_first_yellow_pullback(
        mature, "early"
    )


def _snapshot(*, days: int, reclaim: int, breach: float, close_gap: float):
    return SimpleNamespace(
        white_above_days=days,
        reclaim_days=reclaim,
        touch_breach_pct=breach,
        close_to_yellow_pct=close_gap,
        white_line=10.5,
        yellow_line=10.0,
    )
