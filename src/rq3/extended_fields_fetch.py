"""拉取双击领先指标(合同负债/在建工程/存货/预收/购建固定资产现金流等)。

源: 同花顺 THS 三大报表(stock_financial_debt_ths / _cash_ths / _benefit_ths)。
禁用东财 stock_*_em(push2.eastmoney 持续 RemoteDisconnected)。

口径: 资产负债表项为时点存量(stock); 现金流量表项与营业成本按 `按报告期` 拉取,
为累计 YTD(cumulative)流量,引擎侧需自行差分为单季。落地 schema 字段名见 columns 注释。
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import akshare as ak
import pandas as pd

from rq3.extended_fields_schema import (
    ALL_FIELDS,
    extract_balance,
    extract_benefit,
    extract_cash,
)


DEFAULT_CACHE_DIR = Path("research/rq3/cache/extended")
CASE_STUDY_CODES = ("300308", "300502", "300394", "002463", "600183", "300476")


def fetch_extended_fields(code: str) -> pd.DataFrame:
    debt = ak.stock_financial_debt_ths(symbol=code, indicator="按报告期")
    cash = ak.stock_financial_cash_ths(symbol=code, indicator="按报告期")
    benefit = ak.stock_financial_benefit_ths(symbol=code, indicator="按报告期")

    frames = []
    if debt is not None and not debt.empty:
        frames.append(extract_balance(debt))
    if cash is not None and not cash.empty:
        frames.append(extract_cash(cash))
    if benefit is not None and not benefit.empty:
        frames.append(extract_benefit(benefit))
    if not frames:
        return pd.DataFrame(columns=["report_period", *ALL_FIELDS])

    merged = frames[0]
    for frame in frames[1:]:
        merged = merged.merge(frame, on="report_period", how="outer")
    for field in ALL_FIELDS:
        if field not in merged.columns:
            merged[field] = float("nan")
    merged = merged[["report_period", *ALL_FIELDS]]
    return merged.sort_values("report_period").reset_index(drop=True)


def cache_extended_fields(code: str, cache_dir: Path = DEFAULT_CACHE_DIR) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    df = fetch_extended_fields(code)
    target = cache_dir / f"{code}.csv"
    df.to_csv(target, index=False, encoding="utf-8-sig")
    return target


def _list_panel_codes(panel_dir: Path) -> list[str]:
    return sorted(p.stem for p in panel_dir.glob("*.csv"))


def _run_batch(codes: list[str], cache_dir: Path, sleep: float, skip_existing: bool) -> None:
    total = len(codes)
    for i, code in enumerate(codes, 1):
        target = cache_dir / f"{code}.csv"
        if skip_existing and target.exists():
            continue
        try:
            cache_extended_fields(code, cache_dir)
            print(f"[{i}/{total}] {code} ok", flush=True)
        except Exception as exc:  # noqa: BLE001 - 单票失败不应中断全市场批量
            print(f"[{i}/{total}] {code} FAIL {type(exc).__name__}: {exc}", flush=True)
        time.sleep(sleep)


def main() -> None:
    parser = argparse.ArgumentParser(description="拉取双击领先指标到 rq3 extended 缓存")
    parser.add_argument("--codes", nargs="*", help="指定股票代码; 缺省读 P&L 面板全市场")
    parser.add_argument("--case-study", action="store_true", help="只拉 6 只 case-study 票")
    parser.add_argument(
        "--panel-dir",
        type=Path,
        default=Path("data/financial_quarterly/cn-equity"),
        help="P&L 面板目录,用于枚举全市场代码",
    )
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--sleep", type=float, default=0.5, help="每票间隔秒数,防限流")
    parser.add_argument("--skip-existing", action="store_true")
    # THS 三表逐票串行 ~17s/票, 全市场需 ~25h; 用 i%num_shards==shard 分片并行 N 进程提速
    parser.add_argument("--num-shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    args = parser.parse_args()

    if args.case_study:
        codes = list(CASE_STUDY_CODES)
    elif args.codes:
        codes = args.codes
    else:
        codes = _list_panel_codes(args.panel_dir)
    if args.num_shards > 1:
        codes = [c for i, c in enumerate(codes) if i % args.num_shards == args.shard]
    _run_batch(codes, args.cache_dir, args.sleep, args.skip_existing)


if __name__ == "__main__":
    main()
