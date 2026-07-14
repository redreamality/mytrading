from __future__ import annotations


SCORE_PROFILES = {"duration", "reclaim", "balanced", "early"}


def score_first_yellow_pullback(snapshot, profile: str) -> float:
    duration = min(float(snapshot.white_above_days), 120.0)
    reclaim = max(0.0, 5.0 - float(snapshot.reclaim_days or 0))
    close_strength = max(0.0, float(snapshot.close_to_yellow_pct)) * 100.0
    shallow_touch = max(0.0, 0.05 - abs(float(snapshot.touch_breach_pct))) * 200.0
    line_spread = max(0.0, float(snapshot.white_line / snapshot.yellow_line - 1.0)) * 100.0
    if profile == "duration":
        return duration * 0.5 + reclaim * 2.0
    quality = reclaim * 4.0 + close_strength + shallow_touch + line_spread
    if profile == "reclaim":
        return quality
    if profile == "balanced":
        return quality + duration * 0.1
    return quality + max(0.0, 60.0 - duration) * 0.3
