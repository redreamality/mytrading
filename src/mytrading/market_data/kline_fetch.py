# ABOUTME: K 线数据获取公共 API，提供 fetch_one_kline 和 fetch_kline_batch 入口。
from __future__ import annotations

import datetime as dt
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from mytrading.market_data.date_utils import parse_date, to_yyyymmdd
from mytrading.market_data.kline_cache import (
    csv_count_rows_up_to as _csv_count_rows_up_to,
    csv_first_last_date as _csv_first_last_date,
    read_kline_csv as _read_kline_csv,
    write_kline_csv as _write_kline_csv,
)
from mytrading.market_data.kline_failures import (
    add_failed as _add_failed, load_failed_list as _load_failed_list,
    remove_failed as _remove_failed,
)
from mytrading.market_data.kline_sources import (
    _mootdx_client, fetch_kline_akshare, fetch_kline_mootdx,
)
from mytrading.market_data.kline_source_selection import fetch_covering_end, source_covers_end
from mytrading.market_data.kline_validator import (
    check_kline_quality, find_inconsistency_boundary, verify_cache_consistency,
)
from mytrading.market_data.paths import MarketDataPaths, normalize_adjust, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso
from mytrading.market_data.schema import standardize_kline_df

KlineSource = Literal["cache", "mootdx", "akshare"]

@dataclass(frozen=True)
class FetchOneResult:
    code: str
    ok: bool
    source: KlineSource | None
    updated: bool
    reason: str


def _fail(code: str, paths: MarketDataPaths, src, reason: str) -> FetchOneResult:
    _add_failed(paths.failed_stocks_path, [code])
    return FetchOneResult(code=code, ok=False, source=src, updated=False, reason=reason)


def fetch_one_kline(
    *, code: str, start: str, end: str, adjust: str,
    paths: MarketDataPaths, prov: ProvenanceStore,
    force_update: bool, incremental: bool,
    max_null_ratio: float, min_rows_threshold: int,
    verify_consistency: bool = True,
    consistency_sample_days: int = 3, consistency_tolerance: float = 0.01,
    skip_mootdx: bool = False,
) -> FetchOneResult:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)
    start_d, end_d = parse_date(start), parse_date(end)
    if start_d > end_d:
        raise ValueError("start must be <= end")
    start_ymd, end_ymd = to_yyyymmdd(start_d), to_yyyymmdd(end_d)
    out_path = paths.kline_day_path(code=code, adjust=adjust)

    # cache check
    if out_path.exists() and not force_update:
        dr = _csv_first_last_date(out_path)
        if dr is not None and dr[1] >= end_d:
            return FetchOneResult(code=code, ok=True, source="cache", updated=False, reason="cache hit")

    effective_start_ymd = start_ymd
    old_df: pd.DataFrame | None = None

    if out_path.exists() and not force_update:
        if _csv_count_rows_up_to(out_path, max_rows=min_rows_threshold) < min_rows_threshold:
            effective_start_ymd = "19700101"
            incremental = False
        elif incremental:
            dr = _csv_first_last_date(out_path)
            if dr is not None:
                if dr[1] >= end_d:
                    return FetchOneResult(code=code, ok=True, source="cache", updated=False, reason="already up-to-date")
                effective_start_ymd = to_yyyymmdd(dr[1] - dt.timedelta(days=1))

    if incremental and out_path.exists() and not force_update:
        try:
            old_df = _read_kline_csv(out_path)
        except Exception:
            old_df = None

    # consistency check
    consistency_failed = False
    inconsistent_since: dt.date | None = None
    if verify_consistency and old_df is not None and not old_df.empty and incremental:
        consistency_mootdx = (lambda **_: pd.DataFrame()) if skip_mootdx else fetch_kline_mootdx
        ok_c, _, _ = verify_cache_consistency(
            code=code, cached_df=old_df, adjust=adjust, sample_days=1,
            tolerance=consistency_tolerance,
            fetch_mootdx_fn=consistency_mootdx, fetch_akshare_fn=fetch_kline_akshare,
        )
        if not ok_c:
            inconsistent_since, _ = find_inconsistency_boundary(
                code=code, cached_df=old_df, adjust=adjust,
                tolerance=consistency_tolerance, max_expand_rounds=consistency_sample_days,
                fetch_mootdx_fn=consistency_mootdx, fetch_akshare_fn=fetch_kline_akshare,
            )
            if inconsistent_since is not None:
                consistency_failed = True
                effective_start_ymd = to_yyyymmdd(inconsistent_since)

    df, src, detail = fetch_covering_end(
        code=code, start=effective_start_ymd, end=end_ymd, adjust=adjust,
        end_date=end_d, skip_mootdx=skip_mootdx,
    )
    if df.empty or src is None:
        return _fail(code, paths, None, f"missing requested end {end_d}: {detail}")
    ok, msg = check_kline_quality(df, max_null_ratio=max_null_ratio)
    if not ok:
        return _fail(code, paths, src, f"quality check failed: {msg}")

    # merge incremental
    updated_df = df
    if old_df is not None and not old_df.empty:
        try:
            kept = old_df[old_df["date"] < updated_df["date"].min()]
            updated_df = standardize_kline_df(pd.concat([kept, updated_df], ignore_index=True))
        except Exception:
            updated_df = standardize_kline_df(updated_df)

    _write_kline_csv(out_path, updated_df)
    _remove_failed(paths.failed_stocks_path, [code])
    prov.record(f"kline/cn-equity/day/{adjust}/{code}", {
        "source": src, "fetched_at_utc": utc_now_iso(),
        "requested_start": str(start_d), "requested_end": str(end_d),
        "effective_start": effective_start_ymd, "rows": int(len(updated_df)),
        "min_date": str(updated_df["date"].min()) if not updated_df.empty else None,
        "max_date": str(updated_df["date"].max()) if not updated_df.empty else None,
        "incremental": bool(incremental), "force_update": bool(force_update),
        "consistency_verified": bool(verify_consistency),
        "consistency_failed": bool(consistency_failed),
        "inconsistent_since": str(inconsistent_since) if inconsistent_since else None,
    })
    return FetchOneResult(code=code, ok=True, source=src, updated=True, reason="updated")


def fetch_kline_batch(
    *, codes: list[str], start: str, end: str, adjust: str,
    paths: MarketDataPaths, prov: ProvenanceStore,
    workers: int, force_update: bool, incremental: bool,
    max_null_ratio: float, min_rows_threshold: int,
    verify_consistency: bool = True,
    consistency_sample_days: int = 3, consistency_tolerance: float = 0.01,
    skip_mootdx: bool = False,
) -> tuple[list[FetchOneResult], list[str]]:
    codes = [normalize_cn_equity_code(c) for c in codes]
    if not codes: return [], []
    workers = max(1, int(workers or 1))
    end_d = parse_date(end)
    if not skip_mootdx and len(codes) > 1:
        end_ymd = to_yyyymmdd(end_d)
        probes = codes[: min(3, len(codes))]
        skip_mootdx = not any(
            source_covers_end(code=c, start=end_ymd, end=end_ymd, adjust=adjust, end_date=end_d)
            for c in probes
        )
    results: list[FetchOneResult] = []
    failed: list[str] = []
    kwargs = dict(
        start=start, end=end, adjust=adjust, paths=paths, prov=prov,
        force_update=force_update, incremental=incremental,
        max_null_ratio=max_null_ratio, min_rows_threshold=min_rows_threshold,
        verify_consistency=verify_consistency,
        consistency_sample_days=consistency_sample_days,
        consistency_tolerance=consistency_tolerance,
        skip_mootdx=skip_mootdx,
    )
    if workers <= 1 or len(codes) <= 1:
        for code in codes:
            r = fetch_one_kline(code=code, **kwargs)
            results.append(r)
            if not r.ok:
                failed.append(code)
        return results, failed

    with ProcessPoolExecutor(max_workers=workers) as ex:
        fut_map = {ex.submit(fetch_one_kline, code=c, **kwargs): c for c in codes}
        for fut in as_completed(fut_map):
            c = fut_map[fut]
            try:
                r = fut.result()
            except Exception as e:
                r = FetchOneResult(code=c, ok=False, source=None, updated=False, reason=str(e))
            results.append(r)
            if not r.ok:
                failed.append(c)
    return results, sorted(set(failed))

def load_failed_codes(paths: MarketDataPaths) -> list[str]:
    return _load_failed_list(paths.failed_stocks_path)
