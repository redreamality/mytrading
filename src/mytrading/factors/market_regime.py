"""
红色层择时输入
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from mytrading.market_data.active_market_regime import ActiveMarketRegimeState


@dataclass(frozen=True)
class MarketRegimeInput:
    label: str
    source: str
    as_of_date: str | None = None
    score: float | None = None
    max_exposure: float | None = None
    allow_new_entries: bool = True

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in ("score", "max_exposure"):
            if payload[key] is not None:
                payload[key] = round(float(payload[key]), 4)
        return payload


def build_market_regime_input(
    *,
    label: str,
    source: str,
    as_of_date: str | None = None,
    score: float | None = None,
    max_exposure: float | None = None,
    allow_new_entries: bool | None = None,
) -> MarketRegimeInput:
    normalized = label.strip().lower()
    if normalized not in {"bull", "neutral", "bear"}:
        raise ValueError("market regime label must be bull, neutral, or bear")
    if max_exposure is not None and not 0.0 <= float(max_exposure) <= 1.0:
        raise ValueError("max_exposure must be within [0, 1]")
    if allow_new_entries is None:
        allow_new_entries = normalized != "bear"
    return MarketRegimeInput(
        label=normalized,
        source=source.strip() or "manual",
        as_of_date=as_of_date,
        score=None if score is None else float(score),
        max_exposure=None if max_exposure is None else float(max_exposure),
        allow_new_entries=bool(allow_new_entries),
    )


def market_regime_from_payload(payload: dict[str, Any]) -> MarketRegimeInput:
    return build_market_regime_input(
        label=str(payload.get("label", "neutral")),
        source=str(payload.get("source", "file")),
        as_of_date=payload.get("as_of_date"),
        score=payload.get("score"),
        max_exposure=payload.get("max_exposure"),
        allow_new_entries=payload.get("allow_new_entries"),
    )


def market_regime_from_active_market_state(
    state: ActiveMarketRegimeState,
    *,
    source: str = "0amv",
) -> MarketRegimeInput:
    label = "neutral" if state.regime == "unknown" else state.regime
    return build_market_regime_input(
        label=label,
        source=source,
        as_of_date=state.date,
        score=state.change_pct,
        allow_new_entries=state.regime != "bear",
    )
