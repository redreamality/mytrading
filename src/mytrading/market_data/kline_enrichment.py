# ABOUTME: K 线可选字段补齐，把成交额/换手率/流通股本并入已有日线缓存。
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import time

import pandas as pd

from mytrading.market_data.csv_io import read_csv
from mytrading.market_data.date_utils import parse_date, to_yyyymmdd
from mytrading.market_data.financial import _read_financial_csv
from mytrading.market_data.kline_cache import read_kline_csv, write_kline_csv
from mytrading.market_data.kline_sources import fetch_kline_sina_daily
from mytrading.market_data.paths import MarketDataPaths, normalize_adjust, normalize_cn_equity_code
from mytrading.market_data.schema import standardize_kline_df

MARKET_FIELD_COLUMNS = ["amount", "turnover_rate"]


@dataclass(frozen=True)
class EnrichKlineResult:
    code: str
    ok: bool
    updated: bool
    reason: str
    rows: int = 0
    market_updates: int = 0
    free_float_updates: int = 0


def list_existing_kline_codes(paths: MarketDataPaths, *, adjust: str) -> list[str]:
    adjust = normalize_adjust(adjust)
    root = paths.kline_day_dir / adjust
    if not root.exists():
        return []
    return sorted(path.stem for path in root.glob("*.csv"))


def load_free_float_reports(paths: MarketDataPaths) -> pd.DataFrame:
    if not paths.financial_dir.exists():
        return pd.DataFrame(columns=["code", "report_date", "free_float_shares"])

    frames: list[pd.DataFrame] = []
    for path in sorted(paths.financial_dir.glob("gpcw*.csv")):
        report_date = pd.to_datetime(path.stem[4:], format="%Y%m%d", errors="coerce")
        if pd.isna(report_date):
            continue
        df = _read_financial_csv(path)
        if "code" not in df.columns or "float_a_shares" not in df.columns:
            continue
        part = pd.DataFrame(
            {
                "code": df["code"].astype(str).str.zfill(6),
                "report_date": report_date,
                "free_float_shares": pd.to_numeric(df["float_a_shares"], errors="coerce"),
            }
        )
        frames.append(part.dropna(subset=["free_float_shares"]))
    if not frames:
        return pd.DataFrame(columns=["code", "report_date", "free_float_shares"])
    return pd.concat(frames, ignore_index=True).sort_values(["code", "report_date"])


def enrich_one_kline(
    *,
    code: str,
    paths: MarketDataPaths,
    adjust: str,
    start: str | None = None,
    end: str | None = None,
    force: bool = False,
    free_float_reports: pd.DataFrame | None = None,
) -> EnrichKlineResult:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)
    path = paths.kline_day_path(code=code, adjust=adjust)
    if not path.exists():
        return EnrichKlineResult(code, False, False, "kline csv not found")

    base = read_kline_csv(path)
    if base.empty:
        return EnrichKlineResult(code, False, False, "kline csv is empty")

    min_d = base["date"].min()
    max_d = base["date"].max()
    requested_start = parse_date(start) if start else min_d
    requested_end = parse_date(end) if end else max_d
    start_d = max(requested_start, min_d)
    end_d = min(requested_end, max_d)
    if start_d > end_d:
        raise ValueError("start must be <= end")

    market_updates = 0
    market_error = ""
    market_skipped = bool(end and (requested_end - max_d).days > 30)
    if _needs_market_fields(base, start_d, end_d, force) and not market_skipped:
        fresh, market_error = _fetch_market_fields(
            code=code, start=to_yyyymmdd(start_d), end=to_yyyymmdd(end_d), adjust=adjust,
        )
        base, market_updates = _merge_market_fields(base, fresh, force)

    reports = free_float_reports if free_float_reports is not None else load_free_float_reports(paths)
    base, float_updates = _merge_free_float(base, reports, code, force)
    if market_updates == 0 and float_updates == 0:
        if market_error:
            return EnrichKlineResult(code, False, False, market_error, rows=len(base))
        reason = "stale kline; market fields skipped" if market_skipped else "already enriched"
        return EnrichKlineResult(code, True, False, reason, rows=len(base))

    write_kline_csv(path, standardize_kline_df(base))
    ok = not market_error
    reason = "updated" if ok else f"updated partially; {market_error}"
    return EnrichKlineResult(
        code, ok, True, reason, len(base), market_updates, float_updates,
    )


def enrich_kline_batch(
    *,
    codes: list[str],
    paths: MarketDataPaths,
    adjust: str,
    workers: int,
    start: str | None = None,
    end: str | None = None,
    force: bool = False,
) -> tuple[list[EnrichKlineResult], list[str]]:
    reports = load_free_float_reports(paths)
    clean_codes = [normalize_cn_equity_code(code) for code in codes]
    if not clean_codes:
        return [], []

    kwargs = dict(paths=paths, adjust=adjust, start=start, end=end, force=force, free_float_reports=reports)
    results: list[EnrichKlineResult] = []
    if int(workers or 1) <= 1 or len(clean_codes) <= 1:
        for code in clean_codes:
            try:
                results.append(enrich_one_kline(code=code, **kwargs))
            except Exception as exc:
                results.append(EnrichKlineResult(code, False, False, str(exc)))
    else:
        with ThreadPoolExecutor(max_workers=max(1, int(workers))) as executor:
            futures = {executor.submit(enrich_one_kline, code=code, **kwargs): code for code in clean_codes}
            for future in as_completed(futures):
                try:
                    results.append(future.result())
                except Exception as exc:
                    results.append(EnrichKlineResult(futures[future], False, False, str(exc)))
    failed = sorted({result.code for result in results if not result.ok})
    return results, failed


def _fetch_market_fields(*, code: str, start: str, end: str, adjust: str) -> tuple[pd.DataFrame, str]:
    last_error = ""
    for fetcher in (fetch_kline_sina_daily,):
        for attempt in range(1, 3):
            try:
                df = fetcher(code=code, start=start, end=end, adjust=adjust)
                if not df.empty:
                    return df, ""
                last_error = f"market fetch failed: {fetcher.__name__}: empty result"
            except Exception as exc:
                last_error = f"market fetch failed: {fetcher.__name__}: {type(exc).__name__}: {exc}"
            if attempt < 2:
                time.sleep(0.8 * attempt)
    return pd.DataFrame(), last_error


def _needs_market_fields(base: pd.DataFrame, start_d, end_d, force: bool) -> bool:
    if force or any(col not in base.columns for col in MARKET_FIELD_COLUMNS):
        return True
    in_window = (base["date"] >= start_d) & (base["date"] <= end_d)
    return bool(base.loc[in_window, MARKET_FIELD_COLUMNS].isna().any().any())


def _merge_market_fields(
    base: pd.DataFrame,
    fresh: pd.DataFrame,
    force: bool,
) -> tuple[pd.DataFrame, int]:
    if fresh.empty:
        return base, 0
    fresh = standardize_kline_df(fresh)
    cols = [col for col in MARKET_FIELD_COLUMNS if col in fresh.columns]
    if not cols:
        return base, 0

    out = base.copy()
    market = fresh.drop_duplicates(subset=["date"], keep="last").set_index("date")
    updates = 0
    for col in cols:
        if col not in out.columns:
            out[col] = pd.NA
        values = out["date"].map(market[col])
        mask = values.notna() & (force | out[col].isna())
        out.loc[mask, col] = values[mask]
        updates += int(mask.sum())
    return out, updates


def _merge_free_float(
    base: pd.DataFrame,
    reports: pd.DataFrame,
    code: str,
    force: bool,
) -> tuple[pd.DataFrame, int]:
    if reports.empty:
        return base, 0
    rows = reports[reports["code"] == code].sort_values("report_date")
    if rows.empty:
        return base, 0

    out = base.copy()
    dated = pd.DataFrame({"row_id": out.index, "date_ts": pd.to_datetime(out["date"])})
    matched = pd.merge_asof(
        dated.sort_values("date_ts"),
        rows[["report_date", "free_float_shares"]],
        left_on="date_ts",
        right_on="report_date",
        direction="backward",
    ).set_index("row_id")
    values = matched["free_float_shares"].reindex(out.index)
    if "free_float_shares" not in out.columns:
        out["free_float_shares"] = pd.NA
    mask = values.notna() & (force | out["free_float_shares"].isna())
    out.loc[mask, "free_float_shares"] = values[mask]
    return out, int(mask.sum())
