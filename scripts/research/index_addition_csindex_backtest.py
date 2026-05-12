"""沪深300 / 上证50 调入股回测（中证指数体系，含幸存者偏差）。

数据源：akshare.index_stock_cons —— 返回当前成分股 + 纳入日期。
注意：只能看到当前仍在指数里的"幸存者"，被剔除的股票不可见。
      因此本回测是「调入后表现的最优下限」——如果幸存者都没跑赢，
      被剔除者必然更差。
"""
from __future__ import annotations

import sys
from pathlib import Path

import akshare as ak
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
STOCK_DIR = REPO_ROOT / "data" / "kline" / "cn-equity" / "day" / "qfq"
INDEX_DIR = REPO_ROOT / "data" / "index"
OUT_DIR = REPO_ROOT / "artifacts" / "research" / "index_addition"

INDEX_MAP = {
    "000300": ("sh000300", "沪深300"),
    "000016": ("sh000016", "上证50"),
}

HORIZONS = [10, 20, 60, 120, 180, 250]
START_YEAR_FILTER = 2016


def fetch_inclusions(index_code: str) -> pd.DataFrame:
    df = ak.index_stock_cons(symbol=index_code)
    df = df.rename(columns={
        "品种代码": "stock_code",
        "品种名称": "stock_name",
        "纳入日期": "effective_date",
    })
    df["stock_code"] = df["stock_code"].astype(str).str.zfill(6)
    df["effective_date"] = pd.to_datetime(df["effective_date"])
    df["index_code"] = index_code
    df = df[df["effective_date"].dt.year >= START_YEAR_FILTER].reset_index(drop=True)
    return df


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


def find_entry(df: pd.DataFrame, d0: pd.Timestamp) -> int | None:
    mask = df["date"] > d0
    idx = df.index[mask]
    return int(idx[0]) if len(idx) > 0 else None


def compute(event: pd.Series, idx_df: pd.DataFrame) -> dict | None:
    stock = load_stock(event["stock_code"])
    if stock is None or stock.empty:
        return None
    entry = find_entry(stock, event["effective_date"])
    if entry is None:
        return None
    buy = stock.loc[entry, "open"]
    if not pd.notna(buy) or buy <= 0:
        return None
    idx_entry = find_entry(idx_df, event["effective_date"])
    if idx_entry is None:
        return None
    idx_buy = idx_df.loc[idx_entry, "open"]
    out = {
        "index_code": event["index_code"],
        "effective_date": event["effective_date"].date(),
        "stock_code": event["stock_code"],
        "stock_name": event["stock_name"],
    }
    for h in HORIZONS:
        t, ti = entry + h, idx_entry + h
        if t >= len(stock) or ti >= len(idx_df):
            out[f"ret_{h}"] = None
            out[f"alpha_{h}"] = None
            continue
        r = stock.loc[t, "close"] / buy - 1.0
        ir = idx_df.loc[ti, "close"] / idx_buy - 1.0
        out[f"ret_{h}"] = round(r, 4)
        out[f"alpha_{h}"] = round(r - ir, 4)
    return out


def summarize(df: pd.DataFrame, label: str) -> pd.DataFrame:
    rows = []
    for h in HORIZONS:
        rc, ac = f"ret_{h}", f"alpha_{h}"
        sub = df.dropna(subset=[rc])
        if sub.empty:
            continue
        rows.append({
            "scope": label,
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


def run() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for ic, (idx_file, name) in INDEX_MAP.items():
        idx_df = load_index(idx_file)
        events = fetch_inclusions(ic)
        print(f"[{ic} {name}] inclusions since {START_YEAR_FILTER}: {len(events)}",
              file=sys.stderr)
        for _, ev in events.iterrows():
            r = compute(ev, idx_df)
            if r is not None:
                rows.append(r)

    if not rows:
        print("no rows", file=sys.stderr)
        return
    df = pd.DataFrame(rows)
    detail_path = OUT_DIR / "additions_csindex_returns.tsv"
    df.to_csv(detail_path, sep="\t", index=False)
    print(f"detail -> {detail_path}", file=sys.stderr)

    parts = []
    for ic, (_, name) in INDEX_MAP.items():
        sub = df[df["index_code"] == ic]
        if not sub.empty:
            parts.append(summarize(sub, f"{ic}_{name}"))
    summary = pd.concat(parts, ignore_index=True)
    summary_path = OUT_DIR / "additions_csindex_summary.tsv"
    summary.to_csv(summary_path, sep="\t", index=False)
    print(f"summary -> {summary_path}", file=sys.stderr)

    print("\n=== 横截面汇总（注意：含幸存者偏差，仅当前仍在指数内）===")
    print(summary.to_string(index=False))

    print("\n=== 按调入年份切分 ret_250 ===")
    sub = df.dropna(subset=["ret_250"]).copy()
    sub["year"] = pd.to_datetime(sub["effective_date"]).dt.year
    grp = sub.groupby(["index_code", "year"]).agg(
        n=("ret_250", "count"),
        ret_mean=("ret_250", "mean"),
        ret_median=("ret_250", "median"),
        alpha_mean=("alpha_250", "mean"),
        win_rate=("ret_250", lambda s: (s > 0).mean()),
        hit_30=("ret_250", lambda s: (s >= 0.30).mean()),
    ).round(3)
    print(grp.to_string())


if __name__ == "__main__":
    run()
