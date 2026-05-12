"""扫描 2025-12-15 沪深300 / 上证50 调入股的当前状态与 B1 入场位代理。"""
from __future__ import annotations

import sys
from pathlib import Path

import akshare as ak
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
STOCK_DIR = REPO_ROOT / "data" / "kline" / "cn-equity" / "day" / "qfq"
INDEX_DIR = REPO_ROOT / "data" / "index"
OUT = REPO_ROOT / "artifacts" / "research" / "index_addition" / "csindex_current_scan.tsv"

TARGET_DATE = "2025-12-15"
INDEX_MAP = {
    "000300": ("sh000300", "沪深300"),
    "000016": ("sh000016", "上证50"),
}


def fetch_targets() -> pd.DataFrame:
    frames = []
    for code, (_, name) in INDEX_MAP.items():
        df = ak.index_stock_cons(symbol=code)
        df["纳入日期"] = pd.to_datetime(df["纳入日期"])
        df = df[df["纳入日期"] == TARGET_DATE].copy()
        df["index_code"] = code
        df["index_name"] = name
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out["品种代码"] = out["品种代码"].astype(str).str.zfill(6)
    return out


def load_stock(code: str) -> pd.DataFrame | None:
    p = STOCK_DIR / f"{code}.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def load_index(idx: str) -> pd.DataFrame:
    p = INDEX_DIR / f"{idx}.csv"
    df = pd.read_csv(p)
    df["date"] = pd.to_datetime(df["date"])
    df = df.loc[:, ~df.columns.duplicated()]
    return df.sort_values("date").reset_index(drop=True)


def scan_one(code: str, name: str, idx_code: str, idx_df: pd.DataFrame) -> dict | None:
    df = load_stock(code)
    if df is None or df.empty:
        return None
    d0 = pd.Timestamp(TARGET_DATE)
    after = df[df["date"] > d0].reset_index(drop=True)
    if after.empty:
        return None
    entry = after.iloc[0]["open"]
    high = after["high"].max()
    high_date = after.loc[after["high"].idxmax(), "date"].date()

    full = df.copy()
    full["ema60"] = full["close"].ewm(span=60, adjust=False).mean()
    full["ema120"] = full["close"].ewm(span=120, adjust=False).mean()
    cur = full.iloc[-1]["close"]

    idx_after = idx_df[idx_df["date"] > d0].reset_index(drop=True)
    idx_entry = idx_after.iloc[0]["open"] if not idx_after.empty else None
    idx_cur = idx_df.iloc[-1]["close"]
    idx_ret = idx_cur / idx_entry - 1.0 if idx_entry else None

    cum = cur / entry - 1.0
    dd = cur / high - 1.0
    d_ema60 = cur / full.iloc[-1]["ema60"] - 1.0
    d_ema120 = cur / full.iloc[-1]["ema120"] - 1.0
    alpha = cum - idx_ret if idx_ret is not None else None

    b1 = (cum > 0.08) and (dd <= -0.12) and (-0.05 <= d_ema60 <= 0.05)

    return {
        "index": idx_code,
        "stock_code": code,
        "stock_name": name,
        "entry_open": round(entry, 2),
        "high_after": round(high, 2),
        "high_date": str(high_date),
        "current_close": round(cur, 2),
        "cum_return": round(cum, 4),
        "alpha_vs_idx": round(alpha, 4) if alpha is not None else None,
        "drawdown": round(dd, 4),
        "dist_ema60": round(d_ema60, 4),
        "dist_ema120": round(d_ema120, 4),
        "B1_proxy": "Y" if b1 else "",
    }


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tgt = fetch_targets()
    print(f"2025-12-15 调入合集（含重复 {len(tgt)} 条）", file=sys.stderr)
    idx_dfs = {code: load_index(f) for code, (f, _) in INDEX_MAP.items()}

    rows = []
    for _, r in tgt.iterrows():
        row = scan_one(r["品种代码"], r["品种名称"], r["index_code"],
                       idx_dfs[r["index_code"]])
        if row:
            rows.append(row)
    df = pd.DataFrame(rows).sort_values("cum_return", ascending=False)
    df.to_csv(OUT, sep="\t", index=False)
    print(f"saved -> {OUT}", file=sys.stderr)

    print("\n=== 2025-12-15 沪深300/上证50 调入股当前状态（按累计收益降序）===")
    print(df.to_string(index=False))
    print(f"\n样本胜率: {(df['cum_return'] > 0).mean():.2%}")
    print(f"均值累计收益: {df['cum_return'].mean():.2%}")
    print(f"均值 alpha: {df['alpha_vs_idx'].mean():.2%}")

    print("\n=== B1 入场位代理命中 ===")
    hit = df[df["B1_proxy"] == "Y"]
    if hit.empty:
        print("(暂无 — 多数股票已远离 EMA60 或回撤不足)")
    else:
        print(hit[["index", "stock_code", "stock_name", "cum_return",
                  "drawdown", "dist_ema60"]].to_string(index=False))


if __name__ == "__main__":
    main()
