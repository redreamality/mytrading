from __future__ import annotations

from datetime import date

import pandas as pd


KLINE_COLUMNS = ["date", "open", "high", "low", "close", "volume"]
KLINE_OPTIONAL_COLUMNS = ["amount", "turnover_rate", "free_float_shares"]


def standardize_kline_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = df.loc[:, ~df.columns.duplicated()]

    if "volume" not in df.columns and "vol" in df.columns:
        df["volume"] = df["vol"]

    if "date" not in df.columns:
        if "datetime" in df.columns:
            df["date"] = df["datetime"]
        elif all(c in df.columns for c in ["year", "month", "day"]):
            df["date"] = pd.to_datetime(df[["year", "month", "day"]], errors="coerce")
        else:
            raise ValueError("missing date column")

    dt = pd.to_datetime(df["date"], errors="coerce")
    df["date"] = dt.dt.date

    for c in ["open", "high", "low", "close", "volume"]:
        if c not in df.columns:
            raise ValueError(f"missing column: {c}")
        df[c] = pd.to_numeric(df[c], errors="coerce")

    for c in KLINE_OPTIONAL_COLUMNS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df.dropna(subset=["date", "close"]).copy()
    df = df.drop_duplicates(subset=["date"], keep="last").sort_values("date").reset_index(drop=True)

    # defensive: ensure python date objects
    if not df.empty and not isinstance(df.loc[df.index[0], "date"], date):
        df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date

    out_cols = KLINE_COLUMNS + [c for c in KLINE_OPTIONAL_COLUMNS if c in df.columns]
    return df[out_cols]
