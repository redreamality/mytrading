from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class TradeCandidate:
    code: str
    signal_date: str
    strategy_name: str
    strategy_alias: str
    strategy_params: dict[str, Any]
    close_price: float
    score: float
    rationale: list[str]
    entry_context: dict[str, Any]
    initial_stop_price: float | None
    initial_stop_source: str
    exit_plan: list[str]
    profile: dict[str, Any]
    signal_family: str | None = None
    factor_hits: list[str] | None = None
    factor_snapshots: dict[str, Any] | None = None
    legacy_adapter: bool = False

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["close_price"] = round(self.close_price, 4)
        payload["score"] = round(self.score, 6)
        if self.initial_stop_price is not None:
            payload["initial_stop_price"] = round(self.initial_stop_price, 4)
        return payload
