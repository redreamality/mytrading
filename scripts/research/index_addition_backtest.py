"""验证「指数贡献」假设：调入主样本股在生效日后 N 日的累计收益分布。

数据源：
    - akshare.index_detail_hist_adjust_cni（国证体系调整历史）
    - 本地 qfq 日线 data/kline/cn-equity/day/qfq/{code}.csv
    - 本地指数日线 data/index/{idx}.csv

锚点：以生效日 D0 作为基准；T+1 开盘买入，T+N 收盘计算累计收益与超额收益。
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import akshare as ak
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
STOCK_DIR = REPO_ROOT / "data" / "kline" / "cn-equity" / "day" / "qfq"
INDEX_DIR = REPO_ROOT / "data" / "index"
OUT_DIR = REPO_ROOT / "artifacts" / "research" / "index_addition"

INDEX_MAP = {
    "399006": ("sz399006", "创业板指"),
    "399673": ("sz399673", "创业板50"),
}

HORIZONS = [5, 10, 20, 60, 120, 180, 250]


@dataclass
class AdditionEvent:
    index_code: str
    effective_date: pd.Timestamp
    stock_code: str
    stock_name: str
    industry: str


def fetch_additions(index_code: str) -> list[AdditionEvent]:
    df = ak.index_detail_hist_adjust_cni(symbol=index_code)
    if df.empty:
        return []
    df = df[df["调整类型"] == "+"].copy()
    df["开始日期"] = pd.to_datetime(df["开始日期"])
    return [
        AdditionEvent(
            index_code=index_code,
            effective_date=row["开始日期"],
            stock_code=str(row["样本代码"]).zfill(6),
            stock_name=row["样本简称"],
            industry=row["所属行业"],
        )
        for _, row in df.iterrows()
    ]


def load_stock(code: str) -> pd.DataFrame | None:
    p = STOCK_DIR / f"{code}.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    df["date"] = pd.to_datetime(df["date"])
    return df[["date", "open", "close"]].sort_values("date").reset_index(drop=True)


def load_index(idx: str) -> pd.DataFrame:
    p = INDEX_DIR / f"{idx}.csv"
    df = pd.read_csv(p)
    df["date"] = pd.to_datetime(df["date"])
    df = df.loc[:, ~df.columns.duplicated()]
    return df[["date", "open", "close"]].sort_values("date").reset_index(drop=True)


def find_entry_bar(df: pd.DataFrame, d0: pd.Timestamp) -> int | None:
    """返回 T+1 开盘进场对应的索引（生效日之后的第一根 bar）。"""
    mask = df["date"] > d0
    idx = df.index[mask]
    return int(idx[0]) if len(idx) > 0 else None


def compute_event_returns(
    event: AdditionEvent, idx_df: pd.DataFrame
) -> dict | None:
    stock = load_stock(event.stock_code)
    if stock is None or stock.empty:
        return None
    entry = find_entry_bar(stock, event.effective_date)
    if entry is None:
        return None
    buy = stock.loc[entry, "open"]
    if not pd.notna(buy) or buy <= 0:
        return None
    idx_entry = find_entry_bar(idx_df, event.effective_date)
    if idx_entry is None:
        return None
    idx_buy = idx_df.loc[idx_entry, "open"]

    out = {
        "index_code": event.index_code,
        "effective_date": event.effective_date.date(),
        "stock_code": event.stock_code,
        "stock_name": event.stock_name,
        "industry": event.industry,
        "entry_price": round(buy, 3),
    }
    for h in HORIZONS:
        tgt = entry + h
        idx_tgt = idx_entry + h
        if tgt >= len(stock) or idx_tgt >= len(idx_df):
            out[f"ret_{h}"] = None
            out[f"alpha_{h}"] = None
            continue
        r = stock.loc[tgt, "close"] / buy - 1.0
        ir = idx_df.loc[idx_tgt, "close"] / idx_buy - 1.0
        out[f"ret_{h}"] = round(r, 4)
        out[f"alpha_{h}"] = round(r - ir, 4)
    return out


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for h in HORIZONS:
        rc, ac = f"ret_{h}", f"alpha_{h}"
        sub = df.dropna(subset=[rc])
        if sub.empty:
            continue
        rows.append({
            "horizon": h,
            "n": len(sub),
            "ret_mean": round(sub[rc].mean(), 4),
            "ret_median": round(sub[rc].median(), 4),
            "alpha_mean": round(sub[ac].mean(), 4),
            "alpha_median": round(sub[ac].median(), 4),
            "win_rate": round((sub[rc] > 0).mean(), 4),
            "hit_30pct": round((sub[rc] >= 0.30).mean(), 4),
            "hit_50pct": round((sub[rc] >= 0.50).mean(), 4),
        })
    return pd.DataFrame(rows)


def run(index_codes: list[str]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_rows: list[dict] = []
    for ic in index_codes:
        idx_file, idx_name = INDEX_MAP[ic]
        idx_df = load_index(idx_file)
        events = fetch_additions(ic)
        print(f"[{ic} {idx_name}] additions: {len(events)}", file=sys.stderr)
        for ev in events:
            row = compute_event_returns(ev, idx_df)
            if row is not None:
                all_rows.append(row)

    if not all_rows:
        print("no rows", file=sys.stderr)
        return

    df = pd.DataFrame(all_rows)
    detail_path = OUT_DIR / "additions_returns.tsv"
    df.to_csv(detail_path, sep="\t", index=False)
    print(f"detail -> {detail_path}", file=sys.stderr)

    summary = summarize(df)
    summary_path = OUT_DIR / "additions_summary.tsv"
    summary.to_csv(summary_path, sep="\t", index=False)
    print(f"summary -> {summary_path}", file=sys.stderr)

    print("\n=== 横截面汇总（全部调入事件）===")
    print(summary.to_string(index=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--indices",
        nargs="+",
        default=["399006", "399673"],
        choices=list(INDEX_MAP.keys()),
    )
    args = ap.parse_args()
    run(args.indices)


if __name__ == "__main__":
    main()
