from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

import pandas as pd

from mytrading.io_utils import read_json, write_json
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import utc_now_iso


RegimeLabel = Literal["bull", "bear", "unknown"]
RegimeSignal = Literal["bull_start", "bear_start", "hold", "none"]
BULL_START_THRESHOLD = 0.04
BEAR_START_THRESHOLD = -0.023


@dataclass(frozen=True)
class ActiveMarketRegimeState:
    date: str
    regime: RegimeLabel
    regime_started_on: str | None
    close: float
    previous_close: float | None
    change_pct: float | None
    signal: RegimeSignal
    bull_start_threshold: float = BULL_START_THRESHOLD
    bear_start_threshold: float = BEAR_START_THRESHOLD
    updated_at_utc: str = ""

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["updated_at_utc"] = payload["updated_at_utc"] or utc_now_iso()
        return payload


def update_active_market_regime_state(
    *,
    paths: MarketDataPaths,
    df: pd.DataFrame,
) -> ActiveMarketRegimeState:
    state = build_active_market_regime_state(df)
    write_json(paths.active_market_value_state_path, state.to_dict())
    return state


def load_active_market_regime_state(paths: MarketDataPaths) -> ActiveMarketRegimeState | None:
    if not paths.active_market_value_state_path.exists():
        return None
    payload = read_json(paths.active_market_value_state_path)
    return ActiveMarketRegimeState(
        date=str(payload["date"]),
        regime=_normalize_regime(payload.get("regime")),
        regime_started_on=payload.get("regime_started_on"),
        close=float(payload["close"]),
        previous_close=None if payload.get("previous_close") is None else float(payload["previous_close"]),
        change_pct=None if payload.get("change_pct") is None else float(payload["change_pct"]),
        signal=_normalize_signal(payload.get("signal")),
        bull_start_threshold=float(payload.get("bull_start_threshold", BULL_START_THRESHOLD)),
        bear_start_threshold=float(payload.get("bear_start_threshold", BEAR_START_THRESHOLD)),
        updated_at_utc=str(payload.get("updated_at_utc", "")),
    )


def build_active_market_regime_state(
    df: pd.DataFrame,
    *,
    bull_start_threshold: float = BULL_START_THRESHOLD,
    bear_start_threshold: float = BEAR_START_THRESHOLD,
) -> ActiveMarketRegimeState:
    states = build_active_market_regime_states(
        df,
        bull_start_threshold=bull_start_threshold,
        bear_start_threshold=bear_start_threshold,
    )
    if not states:
        raise ValueError("active market value data is empty")
    return states[-1]


def build_active_market_regime_states(
    df: pd.DataFrame,
    *,
    bull_start_threshold: float = BULL_START_THRESHOLD,
    bear_start_threshold: float = BEAR_START_THRESHOLD,
) -> list[ActiveMarketRegimeState]:
    ordered = _standardize(df)
    if ordered.empty:
        return []
    regime: RegimeLabel = "unknown"
    started_on: str | None = None
    previous_close: float | None = None
    states: list[ActiveMarketRegimeState] = []
    for row in ordered.itertuples(index=False):
        close = float(row.close)
        day = str(row.date)
        signal: RegimeSignal = "none" if previous_close is None else "hold"
        change = None if previous_close is None else (close / previous_close) - 1.0
        if change is not None and change > bull_start_threshold:
            regime = "bull"
            started_on = day
            signal = "bull_start"
        elif change is not None and change < bear_start_threshold:
            regime = "bear"
            started_on = day
            signal = "bear_start"
        states.append(
            ActiveMarketRegimeState(
                date=day,
                regime=regime,
                regime_started_on=started_on,
                close=close,
                previous_close=previous_close,
                change_pct=change,
                signal=signal,
                bull_start_threshold=bull_start_threshold,
                bear_start_threshold=bear_start_threshold,
            )
        )
        previous_close = close
    return states


def format_active_market_regime_summary(state: ActiveMarketRegimeState) -> str:
    change = "n/a" if state.change_pct is None else f"{state.change_pct * 100:.2f}%"
    regime = {"bull": "多头区间", "bear": "空头区间", "unknown": "未知区间"}[state.regime]
    started = state.regime_started_on or "unknown"
    return (
        f"active_market date={state.date} close={state.close:.3f} change={change} "
        f"regime={regime} since={started}"
    )


def _standardize(df: pd.DataFrame) -> pd.DataFrame:
    out = df[["date", "close"]].copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.date
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    return out.dropna(subset=["date", "close"]).drop_duplicates("date").sort_values("date").reset_index(drop=True)


def _normalize_regime(value: object) -> RegimeLabel:
    return value if value in {"bull", "bear", "unknown"} else "unknown"


def _normalize_signal(value: object) -> RegimeSignal:
    return value if value in {"bull_start", "bear_start", "hold", "none"} else "none"
