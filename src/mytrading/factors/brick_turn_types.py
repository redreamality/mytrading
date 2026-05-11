from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BrickTurnParams:
    min_previous_green: int = 4
    strong_body_ratio: float = 2 / 3
    max_lower_wick_ratio: float = 0.25
    volume_lookback: int = 5
    min_volume_ratio: float = 1.0
    max_volume_ratio: float = 25.0
    overheated_gap_pct: float = 0.04
    overheated_volume_ratio: float = 25.0
    max_yellow_distance_pct: float = 0.10
    limit_up_pct: float = 0.095
    min_limit_up_volume_ratio: float = 1.0
    turn_count: int = 4


@dataclass(frozen=True)
class BrickTurnSnapshot:
    passed: bool
    current_color: str
    color_flip: bool
    strong_red: bool
    hammer_like: bool
    previous_green_count: int
    consecutive_red: int
    white_above_yellow: bool
    body_ratio: float
    lower_wick_ratio: float
    volume_ratio: float
    gap_open_pct: float
    yellow_distance_pct: float
    covers_previous_green: bool
    cycle_ready: bool


def failed_brick_turn_snapshot() -> BrickTurnSnapshot:
    return BrickTurnSnapshot(
        False,
        "",
        False,
        False,
        False,
        0,
        0,
        False,
        float("nan"),
        float("nan"),
        float("nan"),
        float("nan"),
        float("nan"),
        False,
        False,
    )
