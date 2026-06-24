from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from mytrading.io_utils import read_json, write_json

from mytrading.close_decision.candidate_contract import TradeCandidate


@dataclass
class ModelPosition:
    code: str
    strategy_name: str
    strategy_alias: str
    strategy_params: dict[str, Any]
    entry_date: str
    entry_price: float
    shares: int
    current_price: float
    entry_context: dict[str, Any]
    initial_stop_price: float | None
    initial_stop_source: str
    exit_plan: list[str]
    profile: dict[str, Any]
    rationale: list[str]
    signal_family: str | None = None
    factor_hits: list[str] | None = None
    factor_snapshots: dict[str, Any] | None = None
    legacy_adapter: bool = False

    @property
    def market_value(self) -> float:
        return self.current_price * self.shares

    @property
    def return_pct(self) -> float:
        if self.entry_price <= 0:
            return 0.0
        return (self.current_price - self.entry_price) / self.entry_price

    @classmethod
    def from_candidate(
        cls,
        candidate: TradeCandidate,
        *,
        shares: int,
        entry_date: date,
    ) -> ModelPosition:
        return cls(
            code=candidate.code,
            strategy_name=candidate.strategy_name,
            strategy_alias=candidate.strategy_alias,
            signal_family=candidate.signal_family,
            strategy_params=dict(candidate.strategy_params),
            entry_date=entry_date.isoformat(),
            entry_price=candidate.close_price,
            shares=shares,
            current_price=candidate.close_price,
            entry_context=dict(candidate.entry_context),
            initial_stop_price=candidate.initial_stop_price,
            initial_stop_source=candidate.initial_stop_source,
            exit_plan=list(candidate.exit_plan),
            profile=dict(candidate.profile),
            rationale=list(candidate.rationale),
            factor_hits=list(candidate.factor_hits or []),
            factor_snapshots=dict(candidate.factor_snapshots or {}),
            legacy_adapter=candidate.legacy_adapter,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "strategy_name": self.strategy_name,
            "strategy_alias": self.strategy_alias,
            "signal_family": self.signal_family,
            "strategy_params": self.strategy_params,
            "entry_date": self.entry_date,
            "entry_price": round(self.entry_price, 4),
            "shares": self.shares,
            "current_price": round(self.current_price, 4),
            "entry_context": self.entry_context,
            "initial_stop_price": None if self.initial_stop_price is None else round(self.initial_stop_price, 4),
            "initial_stop_source": self.initial_stop_source,
            "exit_plan": self.exit_plan,
            "profile": self.profile,
            "rationale": self.rationale,
            "factor_hits": self.factor_hits or [],
            "factor_snapshots": self.factor_snapshots or {},
            "lifecycle_state": _lifecycle_state_from_context(self.entry_context),
            "legacy_adapter": self.legacy_adapter,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ModelPosition:
        cleaned = dict(payload)
        cleaned.pop("lifecycle_state", None)
        return cls(**cleaned)

    def to_position_info(self):
        from mytrading.stoploss import PositionInfo

        return PositionInfo(
            code=self.code,
            buy_date=date.fromisoformat(self.entry_date),
            buy_price=self.entry_price,
            shares=self.shares,
            entry_context=self.entry_context,
        )


@dataclass
class ModelPortfolioState:
    as_of_date: str
    initial_capital: float
    cash: float
    positions: list[ModelPosition] = field(default_factory=list)
    previous_state_date: str | None = None
    pricing_basis: str = "close_reference"

    @property
    def total_equity(self) -> float:
        return self.cash + sum(position.market_value for position in self.positions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "as_of_date": self.as_of_date,
            "initial_capital": round(self.initial_capital, 4),
            "cash": round(self.cash, 4),
            "total_equity": round(self.total_equity, 4),
            "previous_state_date": self.previous_state_date,
            "pricing_basis": self.pricing_basis,
            "positions": [position.to_dict() for position in self.positions],
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ModelPortfolioState:
        return cls(
            as_of_date=payload["as_of_date"],
            initial_capital=float(payload["initial_capital"]),
            cash=float(payload["cash"]),
            positions=[ModelPosition.from_dict(item) for item in payload.get("positions", [])],
            previous_state_date=payload.get("previous_state_date"),
            pricing_basis=payload.get("pricing_basis", "close_reference"),
        )


def load_state_before(
    portfolio_root: Path,
    decision_date: date,
    initial_capital: float,
) -> ModelPortfolioState:
    history_dir = portfolio_root / "history"
    dated_paths: list[tuple[date, Path]] = []
    for path in history_dir.glob("state_*.json"):
        try:
            snapshot_date = date.fromisoformat(path.stem.removeprefix("state_"))
        except ValueError:
            continue
        if snapshot_date < decision_date:
            dated_paths.append((snapshot_date, path))
    if not dated_paths:
        return ModelPortfolioState(as_of_date="", initial_capital=initial_capital, cash=initial_capital)
    _, latest_path = max(dated_paths, key=lambda item: item[0])
    return ModelPortfolioState.from_dict(read_json(latest_path))


def save_state(portfolio_root: Path, state: ModelPortfolioState) -> None:
    history_path = portfolio_root / "history" / f"state_{state.as_of_date}.json"
    payload = state.to_dict()
    write_json(history_path, payload)
    write_json(portfolio_root / "model_state_latest.json", payload)


def _lifecycle_state_from_context(entry_context: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "signal_family",
        "patience_days",
        "release_profit_done",
        "use_release_profit_lifecycle",
        "use_line_defense_lifecycle",
        "lady_first_trim_done",
        "lady_second_trim_done",
        "drip_done",
        "yellow_punch_through_threshold",
        "post_rise_exit_activate_profit",
        "use_zhixing_lifecycle",
    )
    return {key: entry_context[key] for key in keys if key in entry_context}
