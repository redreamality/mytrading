from __future__ import annotations

import datetime as dt
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal


def _force_disable_proxies() -> None:
    """
    强制禁用代理（requests/httpx/urllib3 等通常会读取这些环境变量）。

    说明：很多第三方库默认会信任环境变量里的 HTTP(S)_PROXY / ALL_PROXY。
    这里在程序启动时清理这些变量，并设置 NO_PROXY='*' 以确保直连。
    """
    for key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
    ):
        os.environ.pop(key, None)

    os.environ["NO_PROXY"] = "*"
    os.environ["no_proxy"] = "*"


_force_disable_proxies()

import pandas as pd

pd.options.mode.chained_assignment = None  # suppress SettingWithCopyWarning from akshare

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths, normalize_adjust, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso
from mytrading.market_data.schema import KLINE_COLUMNS, standardize_kline_df


KlineSource = Literal["cache", "mootdx", "akshare"]


def parse_date(value: str) -> dt.date:
    s = str(value).strip()
    if not s:
        raise ValueError("date is empty")
    if s.lower() == "today":
        return dt.date.today()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError("date must be YYYY-MM-DD, YYYYMMDD, or 'today'")


def to_yyyymmdd(d: dt.date) -> str:
    return d.strftime("%Y%m%d")


def _parse_iso_date(s: str) -> dt.date | None:
    s = s.strip()
    if not s:
        return None
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def _csv_count_rows_up_to(path: Path, *, max_rows: int) -> int:
    """
    Count data rows (excluding header) up to max_rows. Returns <= max_rows.
    """
    n = 0
    with path.open("r", encoding="utf-8-sig", errors="ignore") as f:
        _ = f.readline()  # header
        for line in f:
            if line.strip():
                n += 1
                if n >= max_rows:
                    return n
    return n


def _csv_first_last_date(path: Path) -> tuple[dt.date, dt.date] | None:
    """
    Fast path for sorted CSV with first column 'date' in YYYY-MM-DD.
    """
    first: dt.date | None = None
    last: dt.date | None = None

    with path.open("r", encoding="utf-8-sig", errors="ignore") as f:
        header = f.readline()
        if not header:
            return None
        for line in f:
            if not line.strip():
                continue
            parts = line.split(",", 1)
            first = _parse_iso_date(parts[0])
            break

    if first is None:
        return None

    # read tail
    with path.open("rb") as fbin:
        fbin.seek(0, 2)
        size = fbin.tell()
        chunk = min(size, 64 * 1024)
        fbin.seek(-chunk, 2)
        data = fbin.read(chunk)

    lines = [ln for ln in data.splitlines() if ln.strip()]
    for ln in reversed(lines):
        try:
            text = ln.decode("utf-8-sig", errors="ignore")
        except Exception:
            continue
        parts = text.split(",", 1)
        cand = _parse_iso_date(parts[0])
        if cand is not None:
            last = cand
            break

    if last is None:
        return None

    return first, last


def _read_kline_csv(path: Path) -> pd.DataFrame:
    return standardize_kline_df(pd.read_csv(path, encoding="utf-8-sig"))


def _write_kline_csv(path: Path, df: pd.DataFrame) -> None:
    ensure_dir(path.parent)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def check_kline_quality(df: pd.DataFrame, *, max_null_ratio: float) -> tuple[bool, str]:
    if df.empty:
        return False, "empty"
    for c in KLINE_COLUMNS:
        if c not in df.columns:
            return False, f"missing column {c}"
    total = len(df)
    for c in ["open", "high", "low", "close", "volume"]:
        null_ratio = float(df[c].isna().sum()) / float(total)
        if null_ratio > max_null_ratio:
            return False, f"{c} null ratio {null_ratio:.1%} > {max_null_ratio:.1%}"
    return True, "ok"


def verify_cache_consistency(
    *,
    code: str,
    cached_df: pd.DataFrame,
    adjust: str,
    sample_days: int = 3,
    tolerance: float = 0.01,
) -> tuple[bool, str, pd.DataFrame | None]:
    """
    校验缓存数据与数据源的一致性。

    抓取最近 sample_days 天的数据，与缓存比对 close 价格。
    如果差异超过 tolerance（相对误差），则认为不一致。

    Args:
        code: 股票代码
        cached_df: 缓存的 DataFrame
        adjust: 复权类型
        sample_days: 采样天数（默认 3 天）
        tolerance: 容差比例（默认 1%）

    Returns:
        (is_consistent, reason, sample_df)
        - is_consistent: 是否一致
        - reason: 原因说明
        - sample_df: 采样数据（如果不一致可用于后续处理）
    """
    if cached_df.empty or "date" not in cached_df.columns:
        return True, "cache empty, skip verify", None

    # 获取缓存中最近的日期范围
    cached_df = cached_df.sort_values("date")
    last_date = cached_df["date"].max()
    if not isinstance(last_date, dt.date):
        try:
            last_date = pd.to_datetime(last_date).date()
        except Exception:
            return True, "cannot parse last date", None

    # 计算采样范围：从 last_date 往前 sample_days 天
    sample_start = last_date - dt.timedelta(days=sample_days + 5)  # 多取几天以防非交易日
    sample_start_ymd = to_yyyymmdd(sample_start)
    sample_end_ymd = to_yyyymmdd(last_date)

    # 抓取样本数据
    sample_df: pd.DataFrame | None = None
    try:
        sample_df = fetch_kline_mootdx(code=code, start=sample_start_ymd, end=sample_end_ymd, adjust=adjust)
    except Exception:
        pass

    if sample_df is None or sample_df.empty:
        try:
            sample_df = fetch_kline_akshare(code=code, start=sample_start_ymd, end=sample_end_ymd, adjust=adjust)
        except Exception:
            pass

    if sample_df is None or sample_df.empty:
        return True, "cannot fetch sample, skip verify", None

    # 比对数据
    sample_df = sample_df.sort_values("date")
    mismatches: list[str] = []

    for _, row in sample_df.tail(sample_days).iterrows():
        sample_date = row["date"]
        sample_close = row["close"]

        if pd.isna(sample_close) or sample_close <= 0:
            continue

        # 在缓存中查找对应日期
        cached_row = cached_df[cached_df["date"] == sample_date]
        if cached_row.empty:
            continue

        cached_close = cached_row["close"].iloc[0]
        if pd.isna(cached_close) or cached_close <= 0:
            continue

        # 计算相对误差
        rel_error = abs(sample_close - cached_close) / sample_close
        if rel_error > tolerance:
            mismatches.append(
                f"{sample_date}: cache={cached_close:.2f} vs source={sample_close:.2f} (diff={rel_error:.2%})"
            )

    if mismatches:
        return False, f"inconsistent: {'; '.join(mismatches)}", sample_df

    return True, "consistent", sample_df


def find_inconsistency_boundary(
    *,
    code: str,
    cached_df: pd.DataFrame,
    adjust: str,
    tolerance: float = 0.01,
    max_expand_rounds: int = 5,
) -> tuple[dt.date | None, pd.DataFrame | None]:
    """
    通过指数扩大采样范围，定位数据不一致的边界。

    采样天数按 1, 2, 4, 8, 16... 指数增长，直到找到一致的数据或达到最大轮数。
    找到一致范围后，逐天比对确定不一致的最早日期。

    Args:
        code: 股票代码
        cached_df: 缓存的 DataFrame
        adjust: 复权类型
        tolerance: 容差比例（默认 1%）
        max_expand_rounds: 最大扩展轮数（默认 5，即最多检查 16 天）

    Returns:
        (inconsistent_since, sample_df)
        - inconsistent_since: 不一致数据的最早日期，None 表示全部一致
        - sample_df: 已抓取的样本数据，可直接用于替换
    """
    if cached_df.empty or "date" not in cached_df.columns:
        return None, None

    cached_df = cached_df.sort_values("date")
    last_date = cached_df["date"].max()
    if not isinstance(last_date, dt.date):
        try:
            last_date = pd.to_datetime(last_date).date()
        except Exception:
            return None, None

    last_sample_df: pd.DataFrame | None = None

    for round_num in range(max_expand_rounds):
        sample_days = 1 << round_num  # 1, 2, 4, 8, 16...

        is_consistent, reason, sample_df = verify_cache_consistency(
            code=code,
            cached_df=cached_df,
            adjust=adjust,
            sample_days=sample_days,
            tolerance=tolerance,
        )

        if sample_df is not None and not sample_df.empty:
            last_sample_df = sample_df

        if is_consistent:
            # 当前范围一致，用上一轮的数据逐天比对
            if last_sample_df is None or last_sample_df.empty:
                return None, None

            # 逐天比对找出不一致的最早日期
            inconsistent_dates: list[dt.date] = []
            for _, row in last_sample_df.iterrows():
                sample_date = row["date"]
                sample_close = row["close"]

                if pd.isna(sample_close) or sample_close <= 0:
                    continue

                cached_row = cached_df[cached_df["date"] == sample_date]
                if cached_row.empty:
                    continue

                cached_close = cached_row["close"].iloc[0]
                if pd.isna(cached_close) or cached_close <= 0:
                    continue

                rel_error = abs(sample_close - cached_close) / sample_close
                if rel_error > tolerance:
                    if isinstance(sample_date, dt.date):
                        inconsistent_dates.append(sample_date)
                    else:
                        try:
                            inconsistent_dates.append(pd.to_datetime(sample_date).date())
                        except Exception:
                            pass

            if inconsistent_dates:
                return min(inconsistent_dates), last_sample_df
            return None, last_sample_df

    # 达到最大轮数仍不一致，返回最后一次采样的数据
    if last_sample_df is not None and not last_sample_df.empty:
        # 逐天比对
        inconsistent_dates = []
        for _, row in last_sample_df.iterrows():
            sample_date = row["date"]
            sample_close = row["close"]

            if pd.isna(sample_close) or sample_close <= 0:
                continue

            cached_row = cached_df[cached_df["date"] == sample_date]
            if cached_row.empty:
                continue

            cached_close = cached_row["close"].iloc[0]
            if pd.isna(cached_close) or cached_close <= 0:
                continue

            rel_error = abs(sample_close - cached_close) / sample_close
            if rel_error > tolerance:
                if isinstance(sample_date, dt.date):
                    inconsistent_dates.append(sample_date)
                else:
                    try:
                        inconsistent_dates.append(pd.to_datetime(sample_date).date())
                    except Exception:
                        pass

        if inconsistent_dates:
            return min(inconsistent_dates), last_sample_df

    return None, last_sample_df


# --------------------------- data sources --------------------------- #

_mootdx_thread_local = threading.local()


def _mootdx_client():
    from mootdx.quotes import Quotes

    client = getattr(_mootdx_thread_local, "client", None)
    if client is None:
        client = Quotes.factory(market="std")
        _mootdx_thread_local.client = client
    return client


def _adjust_before_mootdx(bfq_data: pd.DataFrame, xdxr_data: pd.DataFrame) -> pd.DataFrame:
    """
    前复权调整算法（来源：StockTradebyZ/fetch_kline.py，做了最小改写以适配本仓库风格）。
    """
    if xdxr_data is None or xdxr_data.empty:
        return bfq_data.copy()

    result = bfq_data.copy().reset_index(drop=True)

    if "datetime" in result.columns:
        result["date"] = pd.to_datetime(result["datetime"], errors="coerce")
    elif all(col in result.columns for col in ["year", "month", "day"]):
        result["date"] = pd.to_datetime(result[["year", "month", "day"]], errors="coerce")

    xdxr_copy = xdxr_data.copy().reset_index(drop=True)
    if all(col in xdxr_copy.columns for col in ["year", "month", "day"]):
        xdxr_copy["date"] = pd.to_datetime(xdxr_copy[["year", "month", "day"]], errors="coerce")

    result = result.sort_values("date")
    xdxr_copy = xdxr_copy.sort_values("date")

    def safe_float(value, default: float = 0.0) -> float:
        if value is None or pd.isna(value):
            return default
        try:
            return float(value)
        except (ValueError, TypeError):
            return default

    for _, xdxr_row in xdxr_copy.iterrows():
        xdxr_date = xdxr_row.get("date")
        if pd.isna(xdxr_date):
            continue

        fenhong = safe_float(xdxr_row.get("fenhong", 0))
        peigujia = safe_float(xdxr_row.get("peigujia", 0))
        songzhuangu = safe_float(xdxr_row.get("songzhuangu", 0))
        peigu = safe_float(xdxr_row.get("peigu", 0))

        mask = result["date"] < xdxr_date
        if not mask.any():
            continue

        if "close" not in result.columns:
            continue

        close_series = pd.to_numeric(result.loc[mask, "close"], errors="coerce")
        if close_series.empty:
            continue
        last_close = float(close_series.iloc[-1])
        if last_close <= 0:
            continue

        # 前复权因子
        try:
            factor = (last_close - fenhong + peigu * peigujia) / (last_close + peigu + songzhuangu)
        except Exception:
            continue

        if not (0 < factor < 10):
            continue

        for col in ["open", "high", "low", "close"]:
            if col in result.columns:
                result.loc[mask, col] = pd.to_numeric(result.loc[mask, col], errors="coerce") * factor

    return result


def fetch_kline_mootdx(
    *, code: str, start: str, end: str, adjust: str, max_retries: int = 2
) -> pd.DataFrame:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)

    start_ts = pd.to_datetime(start, format="%Y%m%d")
    end_ts = pd.to_datetime(end, format="%Y%m%d")

    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            client = _mootdx_client()
            if adjust == "qfq":
                bfq = client.bars(symbol=code, frequency=9)  # type: ignore[arg-type]
                if bfq is None or len(bfq) == 0:
                    return pd.DataFrame()
                try:
                    xdxr = client.xdxr(symbol=code)  # type: ignore[arg-type]
                except Exception:
                    xdxr = None
                if xdxr is not None and len(xdxr) > 0:
                    df = _adjust_before_mootdx(bfq, xdxr)
                else:
                    df = bfq
            else:
                mootdx_adjust = None if adjust == "none" else adjust
                df = client.bars(symbol=code, frequency=9, adjust=mootdx_adjust)  # type: ignore[arg-type]

            if df is None or len(df) == 0:
                return pd.DataFrame()

            df = df.rename(
                columns={
                    "datetime": "date",
                    "vol": "volume",
                }
            )
            df = df.loc[:, ~df.columns.duplicated()]
            df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
            df = df[(df["date"] >= start_ts) & (df["date"] <= end_ts)].copy()
            df = df.rename(columns={"date": "datetime"})  # for standardize_kline_df date inference
            df = standardize_kline_df(df)
            return df
        except Exception as e:
            last_error = e
            if attempt < max_retries:
                import time
                time.sleep(0.1 * (attempt + 1))  # 递增等待
                continue
            break

    if last_error is not None:
        raise last_error
    return pd.DataFrame()


def fetch_kline_akshare(*, code: str, start: str, end: str, adjust: str) -> pd.DataFrame:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)
    ak_adjust = "" if adjust == "none" else adjust

    import akshare as ak

    raw = ak.stock_zh_a_hist(
        symbol=code,
        period="daily",
        start_date=start,
        end_date=end,
        adjust=ak_adjust,
    )
    if raw is None or len(raw) == 0:
        return pd.DataFrame()

    col_map = {
        "日期": "date",
        "开盘": "open",
        "最高": "high",
        "最低": "low",
        "收盘": "close",
        "成交量": "volume",
    }
    raw = raw.rename(columns=col_map)
    df = standardize_kline_df(raw)
    return df


# --------------------------- single / batch fetch --------------------------- #

_failed_list_lock = threading.Lock()


def _load_failed_list(path: Path) -> list[str]:
    if not path.exists():
        return []
    out: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        try:
            out.append(normalize_cn_equity_code(s))
        except ValueError:
            continue
    return sorted(set(out))


def _write_failed_list(path: Path, codes: Iterable[str]) -> None:
    ensure_dir(path.parent)
    uniq = sorted({normalize_cn_equity_code(c) for c in codes})
    if not uniq:
        if path.exists():
            path.unlink()
        return
    path.write_text("\n".join(uniq) + "\n", encoding="utf-8")


def _add_failed(path: Path, codes: Iterable[str]) -> None:
    with _failed_list_lock:
        existing = set(_load_failed_list(path))
        for c in codes:
            existing.add(normalize_cn_equity_code(c))
        _write_failed_list(path, sorted(existing))


def _remove_failed(path: Path, codes: Iterable[str]) -> None:
    with _failed_list_lock:
        existing = set(_load_failed_list(path))
        for c in codes:
            existing.discard(normalize_cn_equity_code(c))
        _write_failed_list(path, sorted(existing))


@dataclass(frozen=True)
class FetchOneResult:
    code: str
    ok: bool
    source: KlineSource | None
    updated: bool
    reason: str


def fetch_one_kline(
    *,
    code: str,
    start: str,
    end: str,
    adjust: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_update: bool,
    incremental: bool,
    max_null_ratio: float,
    min_rows_threshold: int,
    verify_consistency: bool = True,
    consistency_sample_days: int = 3,
    consistency_tolerance: float = 0.01,
) -> FetchOneResult:
    code = normalize_cn_equity_code(code)
    adjust = normalize_adjust(adjust)

    start_d = parse_date(start)
    end_d = parse_date(end)
    if start_d > end_d:
        raise ValueError("start must be <= end")
    start_ymd = to_yyyymmdd(start_d)
    end_ymd = to_yyyymmdd(end_d)

    out_path = paths.kline_day_path(code=code, adjust=adjust)

    # cache check
    if out_path.exists() and not force_update:
        # quick check for "already covered"
        dr = _csv_first_last_date(out_path)
        if dr is not None:
            _first, last = dr
            if last >= end_d:
                return FetchOneResult(code=code, ok=True, source="cache", updated=False, reason="cache hit")

    effective_start_ymd = start_ymd
    old_df: pd.DataFrame | None = None

    if out_path.exists() and not force_update:
        # decide incremental window
        if _csv_count_rows_up_to(out_path, max_rows=min_rows_threshold) < min_rows_threshold:
            # treat as invalid and refetch via akshare (more stable for full history)
            effective_start_ymd = "19700101"
            incremental = False
        elif incremental:
            dr = _csv_first_last_date(out_path)
            if dr is not None:
                _first, last = dr
                if last >= end_d:
                    return FetchOneResult(code=code, ok=True, source="cache", updated=False, reason="already up-to-date")
                prev = last - dt.timedelta(days=1)
                effective_start_ymd = to_yyyymmdd(prev)

    if incremental and out_path.exists() and not force_update:
        try:
            old_df = _read_kline_csv(out_path)
        except Exception:
            old_df = None

    # 一致性校验：在增量更新前验证缓存数据的正确性
    consistency_failed = False
    inconsistent_since: dt.date | None = None
    verified_sample_df: pd.DataFrame | None = None

    if verify_consistency and old_df is not None and not old_df.empty and incremental:
        # 先用少量数据快速校验（1天）
        is_consistent, verify_reason, _ = verify_cache_consistency(
            code=code,
            cached_df=old_df,
            adjust=adjust,
            sample_days=1,
            tolerance=consistency_tolerance,
        )
        if not is_consistent:
            # 数据不一致，通过指数扩大采样定位边界，同时获取已抓取的样本数据
            inconsistent_since, verified_sample_df = find_inconsistency_boundary(
                code=code,
                cached_df=old_df,
                adjust=adjust,
                tolerance=consistency_tolerance,
                max_expand_rounds=consistency_sample_days,  # 复用参数作为最大轮数
            )
            if inconsistent_since is not None:
                consistency_failed = True
                # 从不一致的最早日期开始抓取
                effective_start_ymd = to_yyyymmdd(inconsistent_since)

    # 1) mootdx
    df = pd.DataFrame()
    src: KlineSource | None = None
    try:
        df = fetch_kline_mootdx(code=code, start=effective_start_ymd, end=end_ymd, adjust=adjust)
        if not df.empty:
            src = "mootdx"
    except Exception:
        df = pd.DataFrame()

    # 2) akshare fallback
    if df.empty:
        try:
            df = fetch_kline_akshare(code=code, start=effective_start_ymd, end=end_ymd, adjust=adjust)
            if not df.empty:
                src = "akshare"
        except Exception:
            df = pd.DataFrame()

    if df.empty or src is None:
        _add_failed(paths.failed_stocks_path, [code])
        return FetchOneResult(code=code, ok=False, source=None, updated=False, reason="fetch returned empty")

    ok, msg = check_kline_quality(df, max_null_ratio=max_null_ratio)
    if not ok:
        _add_failed(paths.failed_stocks_path, [code])
        return FetchOneResult(code=code, ok=False, source=src, updated=False, reason=f"quality check failed: {msg}")

    # merge incremental
    updated_df = df
    if old_df is not None and not old_df.empty:
        try:
            new_start = updated_df["date"].min()
            kept = old_df[old_df["date"] < new_start]
            updated_df = pd.concat([kept, updated_df], ignore_index=True)
            updated_df = standardize_kline_df(updated_df)
        except Exception:
            updated_df = standardize_kline_df(updated_df)

    _write_kline_csv(out_path, updated_df)
    _remove_failed(paths.failed_stocks_path, [code])

    prov.record(
        f"kline/cn-equity/day/{adjust}/{code}",
        {
            "source": src,
            "fetched_at_utc": utc_now_iso(),
            "requested_start": str(start_d),
            "requested_end": str(end_d),
            "effective_start": effective_start_ymd,
            "rows": int(len(updated_df)),
            "min_date": str(updated_df["date"].min()) if not updated_df.empty else None,
            "max_date": str(updated_df["date"].max()) if not updated_df.empty else None,
            "incremental": bool(incremental),
            "force_update": bool(force_update),
            "consistency_verified": bool(verify_consistency),
            "consistency_failed": bool(consistency_failed),
            "inconsistent_since": str(inconsistent_since) if inconsistent_since else None,
        },
    )

    return FetchOneResult(code=code, ok=True, source=src, updated=True, reason="updated")


def fetch_kline_batch(
    *,
    codes: list[str],
    start: str,
    end: str,
    adjust: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    workers: int,
    force_update: bool,
    incremental: bool,
    max_null_ratio: float,
    min_rows_threshold: int,
    verify_consistency: bool = True,
    consistency_sample_days: int = 3,
    consistency_tolerance: float = 0.01,
) -> tuple[list[FetchOneResult], list[str]]:
    codes = [normalize_cn_equity_code(c) for c in codes]
    if not codes:
        return [], []

    workers = max(1, int(workers or 1))
    results: list[FetchOneResult] = []
    failed: list[str] = []

    if workers <= 1 or len(codes) <= 1:
        for code in codes:
            r = fetch_one_kline(
                code=code,
                start=start,
                end=end,
                adjust=adjust,
                paths=paths,
                prov=prov,
                force_update=force_update,
                incremental=incremental,
                max_null_ratio=max_null_ratio,
                min_rows_threshold=min_rows_threshold,
                verify_consistency=verify_consistency,
                consistency_sample_days=consistency_sample_days,
                consistency_tolerance=consistency_tolerance,
            )
            results.append(r)
            if not r.ok:
                failed.append(code)
        return results, failed

    with ThreadPoolExecutor(max_workers=workers) as ex:
        fut_to_code = {
            ex.submit(
                fetch_one_kline,
                code=code,
                start=start,
                end=end,
                adjust=adjust,
                paths=paths,
                prov=prov,
                force_update=force_update,
                incremental=incremental,
                max_null_ratio=max_null_ratio,
                min_rows_threshold=min_rows_threshold,
                verify_consistency=verify_consistency,
                consistency_sample_days=consistency_sample_days,
                consistency_tolerance=consistency_tolerance,
            ): code
            for code in codes
        }
        for fut in as_completed(fut_to_code):
            code = fut_to_code[fut]
            try:
                r = fut.result()
            except Exception as e:
                r = FetchOneResult(code=code, ok=False, source=None, updated=False, reason=str(e))
            results.append(r)
            if not r.ok:
                failed.append(code)

    return results, sorted(set(failed))


def load_failed_codes(paths: MarketDataPaths) -> list[str]:
    return _load_failed_list(paths.failed_stocks_path)

