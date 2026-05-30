# ABOUTME: Fetch and normalize CN equity corporate actions for adjustment-factor rebuilds.
from __future__ import annotations

import pandas as pd

from mytrading.market_data.paths import normalize_cn_equity_code

ACTION_COLUMNS = ["date", "cash_dividend", "bonus_ratio", "rights_ratio", "rights_price"]


def fetch_xdxr_mootdx(code: str) -> pd.DataFrame:
    from mytrading.market_data.kline_sources import _mootdx_client

    code = normalize_cn_equity_code(code)
    raw = _mootdx_client().xdxr(symbol=code)  # type: ignore[arg-type]
    return normalize_mootdx_xdxr(raw)


def normalize_mootdx_xdxr(raw: pd.DataFrame | None) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame(columns=ACTION_COLUMNS)
    df = raw.copy()
    if all(col in df.columns for col in ["year", "month", "day"]):
        df["date"] = pd.to_datetime(df[["year", "month", "day"]], errors="coerce")
    if "category" in df.columns:
        df = df[pd.to_numeric(df["category"], errors="coerce").eq(1)]
    return _finalize_actions(
        pd.DataFrame(
            {
                "date": df["date"],
                "cash_dividend": _num(df.get("fenhong")) / 10.0,
                "bonus_ratio": _num(df.get("songzhuangu")) / 10.0,
                "rights_ratio": _num(df.get("peigu")) / 10.0,
                "rights_price": _num(df.get("peigujia")),
            }
        )
    )


def fetch_actions_akshare(code: str) -> pd.DataFrame:
    code = normalize_cn_equity_code(code)
    import akshare as ak

    frames = []
    for indicator in ["分红", "配股"]:
        try:
            raw = ak.stock_history_dividend_detail(symbol=code, indicator=indicator)
        except Exception:
            raw = pd.DataFrame()
        if indicator == "分红":
            frame = normalize_akshare_dividends(raw)
        else:
            frame = normalize_akshare_rights(raw)
        if not frame.empty:
            frames.append(frame)
    if not frames:
        return pd.DataFrame(columns=ACTION_COLUMNS)
    return combine_actions(pd.concat(frames, ignore_index=True))


def normalize_akshare_dividends(raw: pd.DataFrame | None) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame(columns=ACTION_COLUMNS)
    df = raw.copy()
    if "进度" in df.columns:
        df = df[df["进度"].astype(str).eq("实施")]
    return _finalize_actions(
        pd.DataFrame(
            {
                "date": df.get("除权除息日"),
                "cash_dividend": _num(df.get("派息")) / 10.0,
                "bonus_ratio": (_num(df.get("送股")) + _num(df.get("转增"))) / 10.0,
                "rights_ratio": 0.0,
                "rights_price": 0.0,
            }
        )
    )


def normalize_akshare_rights(raw: pd.DataFrame | None) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame(columns=ACTION_COLUMNS)
    df = raw.copy()
    return _finalize_actions(
        pd.DataFrame(
            {
                "date": df.get("除权日"),
                "cash_dividend": 0.0,
                "bonus_ratio": 0.0,
                "rights_ratio": _num(df.get("配股方案")) / 10.0,
                "rights_price": _num(df.get("配股价格")),
            }
        )
    )


def combine_actions(actions: pd.DataFrame) -> pd.DataFrame:
    actions = _finalize_actions(actions)
    if actions.empty:
        return actions
    return (
        actions.groupby("date", as_index=False)
        .agg(
            cash_dividend=("cash_dividend", "sum"),
            bonus_ratio=("bonus_ratio", "sum"),
            rights_ratio=("rights_ratio", "sum"),
            rights_price=("rights_price", "max"),
        )
        .sort_values("date")
        .reset_index(drop=True)
    )


def _finalize_actions(actions: pd.DataFrame) -> pd.DataFrame:
    if actions.empty:
        return pd.DataFrame(columns=ACTION_COLUMNS)
    out = actions.copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.date
    for col in ACTION_COLUMNS[1:]:
        out[col] = _num(out.get(col))
    out = out.dropna(subset=["date"])
    has_action = out[ACTION_COLUMNS[1:4]].abs().sum(axis=1).gt(0)
    return out.loc[has_action, ACTION_COLUMNS].sort_values("date").reset_index(drop=True)


def _num(value) -> pd.Series:
    if value is None:
        return pd.Series(dtype=float)
    return pd.to_numeric(value, errors="coerce").fillna(0.0)
