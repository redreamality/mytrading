from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from mytrading.close_decision.candidate_contract import TradeCandidate


@dataclass
class DecisionAction:
    action: str
    code: str
    strategy_name: str
    strategy_alias: str
    signal_family: str | None
    factor_hits: list[str] | None
    factor_snapshots: dict[str, Any] | None
    reason_lines: list[str]
    reason_key: str | None = None
    decision_layer: str | None = None
    reason_context: dict[str, Any] | None = None
    lifecycle_state: dict[str, Any] | None = None
    reference_price: float | None = None
    shares: int | None = None
    sell_ratio: float | None = None
    target_weight: float | None = None
    initial_stop_price: float | None = None
    exit_plan: list[str] | None = None
    legacy_adapter: bool = False

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "action": self.action,
            "code": self.code,
            "strategy_name": self.strategy_name,
            "strategy_alias": self.strategy_alias,
            "signal_family": self.signal_family,
            "factor_hits": self.factor_hits or [],
            "factor_snapshots": self.factor_snapshots or {},
            "reason_lines": self.reason_lines,
            "reason_key": self.reason_key,
            "decision_layer": self.decision_layer,
            "reason_context": self.reason_context or {},
            "lifecycle_state": self.lifecycle_state or {},
            "reference_price": self.reference_price,
            "shares": self.shares,
            "sell_ratio": self.sell_ratio,
            "target_weight": self.target_weight,
            "initial_stop_price": self.initial_stop_price,
            "exit_plan": self.exit_plan or [],
            "legacy_adapter": self.legacy_adapter,
        }
        for key in ("reference_price", "sell_ratio", "target_weight", "initial_stop_price"):
            if payload[key] is not None:
                payload[key] = round(float(payload[key]), 4)
        return payload


@dataclass
class DecisionBundle:
    decision_date: str
    plan_for: str
    state_input_date: str | None
    market_status: dict[str, Any]
    candidates: list[TradeCandidate]
    actions: list[DecisionAction]
    resulting_state: dict[str, Any]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision_date": self.decision_date,
            "plan_for": self.plan_for,
            "state_input_date": self.state_input_date,
            "market_status": self.market_status,
            "candidates": [candidate.to_dict() for candidate in self.candidates],
            "actions": [action.to_dict() for action in self.actions],
            "resulting_state": self.resulting_state,
            "warnings": self.warnings,
        }
