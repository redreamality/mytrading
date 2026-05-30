"""全市场扫描主表: 每票 × 每财报披露锚点 → 一行。

列 = stock_code, report_period, anchor_date, industry, 各信号 flag + 关键数值,
stretch 原始度量 + 横截面分位 + 4 分位桶, ret/excess_{60,120,240,480,720}d。
build_master_table(codes) 为入口; CLI: python -m rq3.master_table --limit N。
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from rq2.kline_loader import DEFAULT_MYTRADING_DATA_ROOT
from rq3.davis_signals import evaluate_all
from rq3.financial_panel import (
    DEFAULT_EXTENDED_DIR,
    DEFAULT_PANEL_DIR,
    disclosure_anchors,
    load_merged_panel,
    visible_quarters,
)
from rq3.forward_returns import compute_forward_returns
from rq3.industry_lookup import load_industry_map, lookup
from rq3.kline_ohlc import load_index_ohlc, load_stock_ohlc
from rq3.stretch_covariate import assign_stretch_index, compute_raw_stretch

_VISIBLE_QUARTERS = 8


def list_market_codes(panel_dir: Path = DEFAULT_PANEL_DIR) -> list[str]:
    return sorted(p.stem for p in Path(panel_dir).glob("*.csv"))


def build_stock_rows(
    code: str,
    *,
    index_df: pd.DataFrame,
    industry_map: dict[str, str],
    panel_dir: Path,
    extended_dir: Path,
    data_root: Path,
) -> list[dict]:
    panel = load_merged_panel(code, panel_dir=panel_dir, extended_dir=extended_dir)
    if panel.empty:
        return []
    anchors = disclosure_anchors(panel)
    if anchors.empty:
        return []
    stock_df = load_stock_ohlc(code, data_root=data_root)
    if stock_df.empty:
        return []
    industry = lookup(code, industry_map)
    rows: list[dict] = []
    for _, anc in anchors.iterrows():
        anchor_date = anc["anchor_date"]
        visible = visible_quarters(panel, anchor_date, lookback_quarters=_VISIBLE_QUARTERS)
        if visible.empty:
            continue
        row: dict = {
            "stock_code": str(code).zfill(6),
            "report_period": anc["report_period"].strftime("%Y-%m-%d"),
            "anchor_date": pd.Timestamp(anchor_date).strftime("%Y-%m-%d"),
            "anchor_year": int(pd.Timestamp(anchor_date).year),
            "industry": industry,
        }
        row.update(evaluate_all(visible))
        row.update(compute_raw_stretch(stock_df, index_df, anchor_date))
        row.update(compute_forward_returns(stock_df, index_df, anchor_date))
        rows.append(row)
    return rows


def build_master_table(
    codes: list[str] | None = None,
    *,
    panel_dir: Path = DEFAULT_PANEL_DIR,
    extended_dir: Path = DEFAULT_EXTENDED_DIR,
    data_root: Path = DEFAULT_MYTRADING_DATA_ROOT,
    index_symbol: str = "sh000300",
    on_progress=None,
) -> pd.DataFrame:
    if codes is None:
        codes = list_market_codes(panel_dir)
    index_df = load_index_ohlc(symbol=index_symbol, data_root=data_root)
    industry_map = load_industry_map()
    all_rows: list[dict] = []
    for i, code in enumerate(codes, 1):
        try:
            all_rows.extend(build_stock_rows(
                code, index_df=index_df, industry_map=industry_map,
                panel_dir=panel_dir, extended_dir=extended_dir, data_root=data_root,
            ))
        except Exception as exc:  # noqa: BLE001 - 单票失败不应中断全市场扫描
            if on_progress:
                on_progress(i, len(codes), code, f"FAIL {type(exc).__name__}: {exc}")
            continue
        if on_progress:
            on_progress(i, len(codes), code, "ok")
    if not all_rows:
        return pd.DataFrame()
    table = pd.DataFrame(all_rows)
    return assign_stretch_index(table)


def main() -> None:
    parser = argparse.ArgumentParser(description="构建 rq3 财报双击全市场主表")
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 只票(冒烟)")
    parser.add_argument("--codes", nargs="*", help="指定股票代码")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("research/rq3/output/2026-05-29/master_table.csv"),
    )
    args = parser.parse_args()

    codes = args.codes or list_market_codes()
    if args.limit:
        codes = codes[: args.limit]

    def _progress(i: int, total: int, code: str, status: str) -> None:
        if status != "ok" or i % 25 == 0:
            print(f"[{i}/{total}] {code} {status}", flush=True)

    table = build_master_table(codes, on_progress=_progress)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"rows={len(table)} codes={len(codes)} -> {args.out}", flush=True)
    if not table.empty:
        sig_cols = [c for c in table.columns if c.startswith("sig_")]
        lit_counts = {c: int(table[c].sum()) for c in sig_cols}
        print("signal lit counts:", lit_counts, flush=True)


if __name__ == "__main__":
    main()
