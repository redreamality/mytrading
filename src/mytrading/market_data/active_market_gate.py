from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from mytrading.market_data.active_market_regime import (
    ActiveMarketRegimeState,
    build_active_market_regime_states,
    load_active_market_regime_state,
)
from mytrading.market_data.active_market_value import load_active_market_value_daily
from mytrading.market_data.paths import MarketDataPaths


@dataclass(frozen=True)
class ActiveMarketGateDecision:
    date: str
    allowed: bool
    regime: str
    source: str
    source_date: str | None
    rule: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "allowed": self.allowed,
            "regime": self.regime,
            "source": self.source,
            "source_date": self.source_date,
            "rule": self.rule,
            "reason": self.reason,
        }


@dataclass
class ActiveMarketRedLayerGate:
    states: list[ActiveMarketRegimeState]
    block_regimes: set[str] = field(default_factory=lambda: {"bear"})
    missing_data: str = "allow"
    source: str = "0amv"

    @classmethod
    def from_paths(
        cls,
        paths: MarketDataPaths,
        config: dict[str, Any] | None = None,
    ) -> "ActiveMarketRedLayerGate":
        return cls.from_config(config, states=_load_states(paths))

    @classmethod
    def from_config(
        cls,
        config: dict[str, Any] | None = None,
        *,
        states: list[ActiveMarketRegimeState] | None = None,
    ) -> "ActiveMarketRedLayerGate":
        config = config or {}
        return cls(
            states=states or [],
            block_regimes=set(config.get("block_regimes", ["bear"])),
            missing_data=str(config.get("missing_data", "allow")),
            source=str(config.get("source", "0amv")),
        )

    def decision_for(self, day: date) -> ActiveMarketGateDecision:
        state = self._state_on_or_before(day)
        rule = f"block_regimes={sorted(self.block_regimes)}"
        if state is None:
            allowed = self.missing_data != "block"
            return ActiveMarketGateDecision(
                date=day.isoformat(),
                allowed=allowed,
                regime="missing",
                source=self.source,
                source_date=None,
                rule=f"{rule}; missing_data={self.missing_data}",
                reason="0AMV 数据缺失，按配置放行。" if allowed else "0AMV 数据缺失，按配置阻断。",
            )
        allowed = state.regime not in self.block_regimes
        return ActiveMarketGateDecision(
            date=day.isoformat(),
            allowed=allowed,
            regime=state.regime,
            source=self.source,
            source_date=state.date,
            rule=rule,
            reason="0AMV 红色层允许新开仓。" if allowed else f"0AMV 红色层 {state.regime} 阻断新开仓。",
        )

    def metadata(self) -> dict[str, Any]:
        latest = self.states[-1] if self.states else None
        return {
            "enabled": True,
            "source": self.source,
            "block_regimes": sorted(self.block_regimes),
            "missing_data": self.missing_data,
            "latest_date": None if latest is None else latest.date,
            "latest_regime": None if latest is None else latest.regime,
        }

    def _state_on_or_before(self, day: date) -> ActiveMarketRegimeState | None:
        if not self.states:
            return None
        dates = [date.fromisoformat(state.date) for state in self.states]
        index = bisect_right(dates, day) - 1
        return None if index < 0 else self.states[index]


def _load_states(paths: MarketDataPaths) -> list[ActiveMarketRegimeState]:
    if paths.active_market_value_daily_path.exists():
        return build_active_market_regime_states(load_active_market_value_daily(paths))
    state = load_active_market_regime_state(paths)
    return [] if state is None else [state]
