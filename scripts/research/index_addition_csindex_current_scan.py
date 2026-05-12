"""扫描中证体系指数调入股的当前状态。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import akshare as ak
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
STOCK_DIR = REPO_ROOT / "data" / "kline" / "cn-equity" / "day" / "qfq"
INDEX_DIR = REPO_ROOT / "data" / "index"
OUT_DIR = REPO_ROOT / "artifacts" / "research" / "index_addition"
INDEX_MAP = {"000300": ("sh000300", "沪深300"), "000016": ("sh000016", "上证50")}


def fetch_targets(target_date: str) -> pd.DataFrame:
    frames = []
    for code, (_, name) in INDEX_MAP.items():
        df = ak.index_stock_cons(symbol=code)
        df["纳入日期"] = pd.to_datetime(df["纳入日期"])
        df = df[df["纳入日期"] == target_date].copy()
        df["index_code"] = code
        df["index_name"] = name
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out["品种代码"] = out["品种代码"].astype(str).str.zfill(6)
    return out


def load_stock(code: str) -> pd.DataFrame | None:
    path = STOCK_DIR / f"{code}.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def load_index(index_file: str) -> pd.DataFrame:
    df = pd.read_csv(INDEX_DIR / f"{index_file}.csv")
    df["date"] = pd.to_datetime(df["date"])
    return df.loc[:, ~df.columns.duplicated()].sort_values("date").reset_index(drop=True)


def scan_one(row: pd.Series, target_date: str, idx_df: pd.DataFrame) -> dict | None:
    df = load_stock(str(row["品种代码"]).zfill(6))
    if df is None or df.empty:
        return None
    after = df[df["date"] > pd.Timestamp(target_date)].reset_index(drop=True)
    idx_after = idx_df[idx_df["date"] > pd.Timestamp(target_date)].reset_index(drop=True)
    if after.empty or idx_after.empty:
        return None

    entry = after.iloc[0]["open"]
    high = after["high"].max()
    full = df.copy()
    full["ema60"] = full["close"].ewm(span=60, adjust=False).mean()
    full["ema120"] = full["close"].ewm(span=120, adjust=False).mean()
    cur = full.iloc[-1]["close"]
    idx_ret = idx_df.iloc[-1]["close"] / idx_after.iloc[0]["open"] - 1.0
    cum = cur / entry - 1.0
    drawdown = cur / high - 1.0
    dist_ema60 = cur / full.iloc[-1]["ema60"] - 1.0
    b1 = (cum > 0.08) and (drawdown <= -0.12) and (-0.05 <= dist_ema60 <= 0.05)
    return {
        "index": row["index_code"],
        "stock_code": str(row["品种代码"]).zfill(6),
        "stock_name": row["品种名称"],
        "entry_open": round(entry, 2),
        "high_after": round(high, 2),
        "high_date": str(after.loc[after["high"].idxmax(), "date"].date()),
        "current_close": round(cur, 2),
        "cum_return": round(cum, 4),
        "alpha_vs_idx": round(cum - idx_ret, 4),
        "drawdown": round(drawdown, 4),
        "dist_ema60": round(dist_ema60, 4),
        "dist_ema120": round(cur / full.iloc[-1]["ema120"] - 1.0, 4),
        "B1_proxy": "Y" if b1 else "",
    }


def run(target_date: str, output: Path) -> pd.DataFrame:
    output.parent.mkdir(parents=True, exist_ok=True)
    targets = fetch_targets(target_date)
    print(f"{target_date} 中证调入合集（含重复 {len(targets)} 条）", file=sys.stderr)
    idx_dfs = {code: load_index(index_file) for code, (index_file, _) in INDEX_MAP.items()}
    rows = [scan_one(row, target_date, idx_dfs[row["index_code"]]) for _, row in targets.iterrows()]
    df = pd.DataFrame([row for row in rows if row]).sort_values("cum_return", ascending=False)
    df.to_csv(output, sep="\t", index=False)
    print(f"saved -> {output}", file=sys.stderr)
    return df


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-date", default="2025-12-15")
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    output = Path(args.output) if args.output else OUT_DIR / f"csindex_current_scan_{args.target_date}.tsv"
    df = run(args.target_date, output)
    print(df.to_string(index=False))
    print(f"\n样本胜率: {(df['cum_return'] > 0).mean():.2%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
