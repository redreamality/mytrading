# ABOUTME: Rebuild none/qfq/hfq daily K-lines from raw prices plus corporate actions.
from __future__ import annotations

import argparse
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from mytrading.market_data.adjustment_factors import (
    apply_adjustment_factors,
    build_adjustment_factors,
)
from mytrading.market_data.corporate_actions import fetch_actions_akshare, fetch_xdxr_mootdx
from mytrading.market_data.csv_io import write_csv
from mytrading.market_data.kline_sources import fetch_kline_akshare
from mytrading.market_data.paths import MarketDataPaths, default_data_root, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build adjusted K-lines from actions.")
    parser.add_argument("--data-root", default="")
    parser.add_argument("--codes", default="")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--start", default="1990-01-01")
    parser.add_argument("--end", default="today")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--force-update", action="store_true")
    parser.add_argument("--adjusts", default="none,hfq")
    parser.add_argument("--actions-source", choices=["mootdx", "akshare", "auto"], default="auto")
    parser.add_argument("--allow-failures", action="store_true")
    parser.add_argument("--record-provenance", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    data_root = Path(args.data_root) if args.data_root else default_data_root()
    paths = MarketDataPaths(data_root)
    codes = _resolve_codes(paths, args.codes, args.offset, args.limit)
    adjusts = [item.strip() for item in args.adjusts.split(",") if item.strip()]
    workers = max(1, int(args.workers))
    jobs = [
        (
            code, str(data_root), args.start, args.end, adjusts,
            args.force_update, args.actions_source, args.record_provenance,
        )
        for code in codes
    ]
    results = []
    if workers == 1:
        for job in jobs:
            result = build_one(*job)
            results.append(result)
            print(_format_result(result), flush=True)
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(build_one, *job) for job in jobs]
            for future in as_completed(futures):
                result = future.result()
                results.append(result)
                print(_format_result(result), flush=True)
    ok = sum(1 for item in results if item["ok"])
    updated = sum(1 for item in results if item.get("updated"))
    failed = [item for item in results if not item["ok"]]
    print(f"build-adjusted done: total={len(results)} ok={ok} updated={updated} failed={len(failed)}")
    return 0 if (not failed or args.allow_failures) else 1


def build_one(
    code: str,
    data_root: str,
    start: str,
    end: str,
    adjusts: list[str],
    force_update: bool,
    actions_source: str,
    record_provenance: bool,
) -> dict:
    code = normalize_cn_equity_code(code)
    paths = MarketDataPaths(Path(data_root))
    targets = [paths.kline_day_path(code=code, adjust=adjust) for adjust in adjusts]
    targets += [paths.xdxr_path(code=code), paths.adjustment_factor_path(code=code)]
    if not force_update and all(path.exists() for path in targets):
        return {"code": code, "ok": True, "updated": False, "reason": "cache hit"}
    try:
        raw = _fetch_raw_with_retries(code, start, end)
        if raw.empty:
            return {"code": code, "ok": False, "updated": False, "reason": "raw empty"}
        actions, action_source = _fetch_actions(code, actions_source)
        factors = build_adjustment_factors(raw, actions)
        write_csv(paths.xdxr_path(code=code), actions)
        write_csv(paths.adjustment_factor_path(code=code), factors)
        for adjust in adjusts:
            adjusted = apply_adjustment_factors(raw, factors, adjust=adjust)
            write_csv(paths.kline_day_path(code=code, adjust=adjust), adjusted)
        if record_provenance:
            _record_provenance(paths, code, raw, actions, factors, adjusts, action_source, start, end)
        return {
            "code": code,
            "ok": True,
            "updated": True,
            "rows": int(len(raw)),
            "actions": int(len(actions)),
            "source": action_source,
        }
    except Exception as exc:
        return {"code": code, "ok": False, "updated": False, "reason": f"{type(exc).__name__}: {exc}"}


def _fetch_actions(code: str, source: str) -> tuple[pd.DataFrame, str]:
    if source in {"mootdx", "auto"}:
        try:
            actions = fetch_xdxr_mootdx(code)
            if not actions.empty or source == "mootdx":
                return actions, "mootdx"
        except Exception:
            if source == "mootdx":
                raise
    return fetch_actions_akshare(code), "akshare"


def _fetch_raw_with_retries(code: str, start: str, end: str) -> pd.DataFrame:
    last = pd.DataFrame()
    for attempt in range(3):
        try:
            last = fetch_kline_akshare(code=code, start=start, end=end, adjust="none")
        except Exception:
            last = pd.DataFrame()
        if not last.empty:
            return last
        time.sleep(0.5 * (attempt + 1))
    return last


def _record_provenance(
    paths: MarketDataPaths,
    code: str,
    raw: pd.DataFrame,
    actions: pd.DataFrame,
    factors: pd.DataFrame,
    adjusts: list[str],
    action_source: str,
    start: str,
    end: str,
) -> None:
    prov = ProvenanceStore(paths.provenance_path)
    payload = {
        "source": "raw_kline_plus_corporate_actions",
        "raw_source": "akshare",
        "action_source": action_source,
        "fetched_at_utc": utc_now_iso(),
        "requested_start": start,
        "requested_end": end,
        "rows": int(len(raw)),
        "actions": int(len(actions)),
        "factor_rows": int(len(factors)),
        "min_date": str(raw["date"].min()) if not raw.empty else None,
        "max_date": str(raw["date"].max()) if not raw.empty else None,
    }
    prov.record(f"corporate-actions/cn-equity/xdxr/{code}", payload)
    prov.record(f"kline/cn-equity/adjustment-factors/{code}", payload)
    for adjust in adjusts:
        prov.record(f"kline/cn-equity/day/{adjust}/{code}", {**payload, "adjust": adjust})


def _resolve_codes(paths: MarketDataPaths, codes_arg: str, offset: int, limit: int) -> list[str]:
    if codes_arg.strip():
        codes = [normalize_cn_equity_code(c) for c in codes_arg.split(",") if c.strip()]
    else:
        qfq_dir = paths.kline_day_dir / "qfq"
        codes = [p.stem for p in sorted(qfq_dir.glob("*.csv"))]
    codes = codes[max(0, offset) :]
    return codes[:limit] if limit and limit > 0 else codes


def _format_result(result: dict) -> str:
    if result["ok"]:
        return (
            f"{result['code']} ok updated={result.get('updated')} rows={result.get('rows', '-')}"
            f" actions={result.get('actions', '-')} source={result.get('source', '-')}"
        )
    return f"{result['code']} failed {result.get('reason')}"


if __name__ == "__main__":
    raise SystemExit(main())
