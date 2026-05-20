# ABOUTME: Build qfq/hfq adjustment factors from raw K-line data and corporate actions.
from __future__ import annotations

import numpy as np
import pandas as pd

from mytrading.market_data.schema import standardize_kline_df

PRICE_COLUMNS = ["open", "high", "low", "close"]


def build_adjustment_factors(raw_df: pd.DataFrame, actions_df: pd.DataFrame) -> pd.DataFrame:
    raw = standardize_kline_df(raw_df)
    if raw.empty:
        return pd.DataFrame(columns=["date", "hfq_factor", "qfq_factor", "action_count"])

    factors = pd.DataFrame(
        {
            "date": raw["date"],
            "hfq_factor": np.ones(len(raw), dtype=float),
            "action_count": np.zeros(len(raw), dtype=int),
        }
    )
    actions = _normalize_actions(actions_df)
    for _, action in actions.iterrows():
        event_factor = _event_qfq_factor(raw, action)
        if event_factor is None:
            continue
        event_date = action["date"]
        mask = factors["date"] >= event_date
        factors.loc[mask, "hfq_factor"] *= 1.0 / event_factor
        factors.loc[mask, "action_count"] += 1

    latest = float(factors["hfq_factor"].iloc[-1])
    factors["qfq_factor"] = factors["hfq_factor"] / latest if latest > 0 else 1.0
    return factors[["date", "hfq_factor", "qfq_factor", "action_count"]]


def apply_adjustment_factors(
    raw_df: pd.DataFrame, factors_df: pd.DataFrame, *, adjust: str
) -> pd.DataFrame:
    if adjust == "none":
        return standardize_kline_df(raw_df)
    if adjust not in {"qfq", "hfq"}:
        raise ValueError("adjust must be one of: qfq, hfq, none")

    raw = standardize_kline_df(raw_df)
    factors = factors_df[["date", f"{adjust}_factor"]].copy()
    factors["date"] = pd.to_datetime(factors["date"], errors="coerce").dt.date
    merged = raw.merge(factors, on="date", how="left")
    factor_col = f"{adjust}_factor"
    merged[factor_col] = pd.to_numeric(merged[factor_col], errors="coerce").ffill().fillna(1.0)
    for col in PRICE_COLUMNS:
        merged[col] = pd.to_numeric(merged[col], errors="coerce") * merged[factor_col]
    return standardize_kline_df(merged)


def adjust_before_mootdx(bfq_data: pd.DataFrame, xdxr_data: pd.DataFrame) -> pd.DataFrame:
    from mytrading.market_data.corporate_actions import normalize_mootdx_xdxr

    actions = normalize_mootdx_xdxr(xdxr_data)
    factors = build_adjustment_factors(bfq_data, actions)
    return apply_adjustment_factors(bfq_data, factors, adjust="qfq")


def _normalize_actions(actions_df: pd.DataFrame) -> pd.DataFrame:
    if actions_df is None or actions_df.empty:
        return pd.DataFrame(
            columns=["date", "cash_dividend", "bonus_ratio", "rights_ratio", "rights_price"]
        )
    actions = actions_df.copy()
    actions["date"] = pd.to_datetime(actions["date"], errors="coerce").dt.date
    for col in ["cash_dividend", "bonus_ratio", "rights_ratio", "rights_price"]:
        if col not in actions.columns:
            actions[col] = 0.0
        actions[col] = pd.to_numeric(actions[col], errors="coerce").fillna(0.0)
    actions = actions.dropna(subset=["date"])
    has_action = (
        actions["cash_dividend"].ne(0)
        | actions["bonus_ratio"].ne(0)
        | actions["rights_ratio"].ne(0)
    )
    return actions.loc[has_action].sort_values("date").reset_index(drop=True)


def _event_qfq_factor(raw: pd.DataFrame, action: pd.Series) -> float | None:
    previous = raw[raw["date"] < action["date"]]
    if previous.empty:
        return None
    pre_close = float(previous.iloc[-1]["close"])
    if pre_close <= 0:
        return None
    bonus = float(action["bonus_ratio"])
    rights = float(action["rights_ratio"])
    denominator = 1.0 + bonus + rights
    if denominator <= 0:
        return None
    theoretical = (
        pre_close
        - float(action["cash_dividend"])
        + rights * float(action["rights_price"])
    ) / denominator
    factor = theoretical / pre_close
    if not (0 < factor < 10):
        return None
    return factor
