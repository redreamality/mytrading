from __future__ import annotations

from pathlib import Path
from typing import Literal, Sequence

import pandas as pd

from mytrading.io_utils import write_json
from mytrading.market_data.active_market_client import (
    fetch_0amv_daily_history,
    fetch_latest_0amv_daily,
)
from mytrading.market_data.active_market_regime import update_active_market_regime_state
from mytrading.market_data.csv_io import read_csv, write_csv
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


ActiveMarketValueSource = Literal["cache", "0amv-private-tcp"]


def fetch_active_market_value_daily(
    *,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    full_history: bool = False,
    auth_frame: Path | str | None = None,
    remotes: str | Sequence[str] | None = None,
    port: int = 8081,
    connect_timeout: float = 5.0,
    auth_timeout: float = 2.0,
    query_timeout: float = 8.0,
    page_size: int = 550,
    page_sleep: float = 0.15,
    max_pages: int = 100,
) -> tuple[pd.DataFrame, ActiveMarketValueSource]:
    if full_history:
        metadata, rows = fetch_0amv_daily_history(
            auth_frame=auth_frame,
            remotes=remotes,
            port=port,
            connect_timeout=connect_timeout,
            auth_timeout=auth_timeout,
            query_timeout=query_timeout,
            page_size=page_size,
            page_sleep=page_sleep,
            max_pages=max_pages,
        )
        df = _rows_to_df(rows)
    else:
        metadata, rows = fetch_latest_0amv_daily(
            auth_frame=auth_frame,
            remotes=remotes,
            port=port,
            connect_timeout=connect_timeout,
            auth_timeout=auth_timeout,
            query_timeout=query_timeout,
        )
        latest = _rows_to_df(rows)
        if latest.empty:
            raise RuntimeError("0AMV fetch returned no daily rows")
        old = load_active_market_value_daily(paths)
        old_date = old["date"].max() if not old.empty else None
        latest_date = latest["date"].max()
        if old_date and latest_date < old_date:
            raise RuntimeError(f"0AMV source behind cache: latest={latest_date} cached={old_date}")
        if old_date and (latest_date - old_date).days > 1:
            history_metadata, history_rows = fetch_0amv_daily_history(
                auth_frame=auth_frame,
                remotes=remotes,
                port=port,
                connect_timeout=connect_timeout,
                auth_timeout=auth_timeout,
                query_timeout=query_timeout,
                page_size=page_size,
                page_sleep=page_sleep,
                max_pages=max_pages,
            )
            metadata = {**history_metadata, "backfill_reason": "latest_gap", "latest_probe": metadata}
            history = _rows_to_df(history_rows)
            if not {old_date, latest_date}.issubset(history["date"]):
                raise RuntimeError(f"0AMV incomplete backfill: expected {old_date} through {latest_date}")
            latest = history[history["date"] > old_date]
        df = _standardize_daily_df(pd.concat([old, latest], ignore_index=True)) if not old.empty else latest
    if df.empty:
        raise RuntimeError("0AMV fetch returned no daily rows")
    _persist(paths=paths, prov=prov, df=df, metadata=metadata, full_history=full_history)
    return df, "0amv-private-tcp"


def load_active_market_value_daily(paths: MarketDataPaths) -> pd.DataFrame:
    path = paths.active_market_value_daily_path
    if not path.exists():
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume", "amount"])
    return _standardize_daily_df(read_csv(path))


def _persist(
    *,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    df: pd.DataFrame,
    metadata: dict,
    full_history: bool,
) -> None:
    write_csv(paths.active_market_value_daily_path, df)
    payload = {
        "generated_at_utc": utc_now_iso(),
        "mode": "full_history" if full_history else "latest",
        "rows": int(len(df)),
        "min_date": str(df["date"].min()),
        "max_date": str(df["date"].max()),
        "protocol": metadata,
    }
    write_json(paths.active_market_value_metadata_path, payload)
    update_active_market_regime_state(paths=paths, df=df)
    prov.record(
        "active_market_value/0AMV/day",
        {
            "source": "0amv-private-tcp",
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
            "min_date": payload["min_date"],
            "max_date": payload["max_date"],
            "mode": payload["mode"],
        },
    )


def _rows_to_df(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume", "amount"])
    df = pd.DataFrame(rows)
    return _standardize_daily_df(df)


def _standardize_daily_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if df.empty:
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume", "amount"])
    if "date" not in df.columns:
        raise ValueError("active market value data misses date column")
    raw_dates = df["date"].astype(str).str.replace("-", "", regex=False)
    df["date"] = pd.to_datetime(raw_dates, format="%Y%m%d", errors="coerce").dt.date
    for column in ["open", "high", "low", "close", "volume", "amount"]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")
    keep = [c for c in ["date", "open", "high", "low", "close", "volume", "amount"] if c in df.columns]
    df = df[keep].dropna(subset=["date", "close"])
    return df.drop_duplicates(subset=["date"], keep="last").sort_values("date").reset_index(drop=True)
