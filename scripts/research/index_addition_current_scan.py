"""扫描国证体系指数调入股的当前状态。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import akshare as ak
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
STOCK_DIR = REPO_ROOT / "data" / "kline" / "cn-equity" / "day" / "qfq"
OUT_DIR = REPO_ROOT / "artifacts" / "research" / "index_addition"
INDEX_CODES = ["399006", "399673"]


def fetch_recent_additions(target_date: str) -> pd.DataFrame:
    frames = []
    for index_code in INDEX_CODES:
        df = ak.index_detail_hist_adjust_cni(symbol=index_code)
        df = df[(df["调整类型"] == "+") & (df["开始日期"] == target_date)].copy()
        df["index_code"] = index_code
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out["样本代码"] = out["样本代码"].astype(str).str.zfill(6)
    return out.drop_duplicates(subset=["样本代码"]).reset_index(drop=True)


def load_stock(code: str) -> pd.DataFrame | None:
    path = STOCK_DIR / f"{code}.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def scan_one(row: pd.Series, target_date: str) -> dict | None:
    df = load_stock(str(row["样本代码"]).zfill(6))
    if df is None or df.empty:
        return None
    after = df[df["date"] > pd.Timestamp(target_date)].reset_index(drop=True)
    if after.empty:
        return None

    entry = after.iloc[0]["open"]
    high = after["high"].max()
    full = df.copy()
    full["ema60"] = full["close"].ewm(span=60, adjust=False).mean()
    full["ema120"] = full["close"].ewm(span=120, adjust=False).mean()
    last = full.iloc[-1]
    cur = last["close"]
    cum = cur / entry - 1.0
    drawdown = cur / high - 1.0
    dist_ema60 = cur / last["ema60"] - 1.0
    b1 = (cum > 0.1) and (drawdown <= -0.12) and (-0.05 <= dist_ema60 <= 0.05)
    return {
        "index_code": row["index_code"],
        "stock_code": str(row["样本代码"]).zfill(6),
        "stock_name": row["样本简称"],
        "industry": row["所属行业"],
        "entry_open": round(entry, 2),
        "high_after": round(high, 2),
        "high_date": str(after.loc[after["high"].idxmax(), "date"].date()),
        "current_close": round(cur, 2),
        "cum_return": round(cum, 4),
        "from_high_drawdown": round(drawdown, 4),
        "dist_ema60": round(dist_ema60, 4),
        "dist_ema120": round(cur / last["ema120"] - 1.0, 4),
        "B1_proxy": "Y" if b1 else "",
    }


def run(target_date: str, output: Path) -> pd.DataFrame:
    output.parent.mkdir(parents=True, exist_ok=True)
    additions = fetch_recent_additions(target_date)
    print(f"{target_date} 国证调入合集（去重 {len(additions)} 只）", file=sys.stderr)
    rows = [scan_one(row, target_date) for _, row in additions.iterrows()]
    df = pd.DataFrame([row for row in rows if row]).sort_values("cum_return", ascending=False)
    df.to_csv(output, sep="\t", index=False)
    print(f"saved -> {output}", file=sys.stderr)
    return df


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-date", default="2025-12-15")
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    output = Path(args.output) if args.output else OUT_DIR / f"current_scan_{args.target_date}.tsv"
    df = run(args.target_date, output)
    print(df.to_string(index=False))
    hit = df[df["B1_proxy"] == "Y"]
    print("\n=== B1 入场位代理命中 ===")
    if hit.empty:
        print("(暂无)")
    else:
        cols = ["stock_code", "stock_name", "cum_return", "from_high_drawdown"]
        print(hit[cols].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
