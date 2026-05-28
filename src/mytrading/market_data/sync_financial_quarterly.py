from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from mytrading.market_data.paths import MarketDataPaths, normalize_cn_equity_code


MIN_REPORT_PERIOD_TARGET = "2026-03-31"


@dataclass
class QuarterlySyncStats:
    total: int = 0
    skipped: int = 0
    fetched: int = 0
    failed: int = 0
    started_at: float = 0.0

    def as_dict(self) -> dict:
        return {
            "total": self.total,
            "skipped": self.skipped,
            "fetched": self.fetched,
            "failed": self.failed,
            "elapsed_sec": round(time.time() - self.started_at, 1),
        }


def list_target_codes(paths: MarketDataPaths) -> list[str]:
    qfq_dir = paths.kline_day_dir / "qfq"
    if not qfq_dir.exists():
        return []
    codes = sorted(p.stem for p in qfq_dir.glob("*.csv"))
    return [normalize_cn_equity_code(c) for c in codes if c.isdigit()]


def is_cache_fresh(csv_path: Path, target_period: str = MIN_REPORT_PERIOD_TARGET) -> bool:
    if not csv_path.exists():
        return False
    try:
        df = pd.read_csv(csv_path)
    except Exception:
        return False
    if df.empty or "report_period" not in df.columns:
        return False
    df["report_period"] = pd.to_datetime(df["report_period"], errors="coerce")
    latest = df["report_period"].dropna().max()
    if pd.isna(latest):
        return False
    return latest >= pd.Timestamp(target_period)


def sync_quarterly_financials_for_all(
    paths: MarketDataPaths,
    *,
    skip_existing: bool = True,
    rate_limit_seconds: float = 2.0,
    limit: int | None = None,
    codes: list[str] | None = None,
    log_every: int = 50,
) -> QuarterlySyncStats:
    from rq2.sources.akshare_financials import fetch_quarterly_financials

    paths.financial_quarterly_dir.mkdir(parents=True, exist_ok=True)
    target_codes = codes if codes is not None else list_target_codes(paths)
    if limit is not None:
        target_codes = target_codes[:limit]

    stats = QuarterlySyncStats(total=len(target_codes), started_at=time.time())
    failures: list[dict] = []

    for idx, code in enumerate(target_codes, start=1):
        csv_path = paths.financial_quarterly_path(code=code)
        if skip_existing and is_cache_fresh(csv_path):
            stats.skipped += 1
        else:
            ok = _fetch_and_write(code, csv_path, fetch_quarterly_financials)
            if ok:
                stats.fetched += 1
            else:
                stats.failed += 1
                failures.append({"code": code, "reason": "fetch_returned_empty_or_error"})
            time.sleep(rate_limit_seconds)
        if idx % log_every == 0:
            elapsed = time.time() - stats.started_at
            print(
                f"[fin_quarterly] {idx}/{stats.total} "
                f"skipped={stats.skipped} fetched={stats.fetched} failed={stats.failed} "
                f"elapsed={elapsed:.0f}s",
                flush=True,
            )

    if failures:
        _append_failures(paths.financial_quarterly_failures_path, failures)
    return stats


def _fetch_and_write(code: str, csv_path: Path, fetcher) -> bool:
    try:
        df = fetcher(code, lookback_quarters=40)
    except Exception:
        return False
    if df is None or df.empty:
        return False
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    return True


def _append_failures(failures_path: Path, failures: list[dict]) -> None:
    failures_path.parent.mkdir(parents=True, exist_ok=True)
    new = pd.DataFrame(failures)
    new["timestamp"] = pd.Timestamp.utcnow().isoformat()
    if failures_path.exists():
        try:
            existing = pd.read_csv(failures_path)
            new = pd.concat([existing, new], ignore_index=True)
        except Exception:
            pass
    new.to_csv(failures_path, index=False, encoding="utf-8-sig")
