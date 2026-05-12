"""扫描 2025-12-15 创业板指/创业板50 调入股的当前状态。

输出每只股的：
- 生效日开盘价、当前价、累计收益
- 生效日后最高价、回撤深度
- 距 60 日 EMA / 120 日 EMA 距离（B1 代理）
- 简易 B1 位标记：回撤 >= 15% 且距 EMA60 < 5%
"""
from __future__ import annotations

import sys
from pathlib import Path

import akshare as ak
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
STOCK_DIR = REPO_ROOT / "data" / "kline" / "cn-equity" / "day" / "qfq"
OUT = REPO_ROOT / "artifacts" / "research" / "index_addition" / "current_scan.tsv"

TARGET_DATE = "2025-12-15"


def fetch_recent_additions() -> pd.DataFrame:
    frames = []
    for ic in ["399006", "399673"]:
        d = ak.index_detail_hist_adjust_cni(symbol=ic)
        d = d[(d["调整类型"] == "+") & (d["开始日期"] == TARGET_DATE)].copy()
        d["index_code"] = ic
        frames.append(d)
    df = pd.concat(frames, ignore_index=True)
    df["样本代码"] = df["样本代码"].astype(str).str.zfill(6)
    df = df.drop_duplicates(subset=["样本代码"]).reset_index(drop=True)
    return df


def load_stock(code: str) -> pd.DataFrame | None:
    p = STOCK_DIR / f"{code}.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def scan_one(code: str, name: str, industry: str, idx: str) -> dict | None:
    df = load_stock(code)
    if df is None or df.empty:
        return None
    d0 = pd.Timestamp(TARGET_DATE)
    after = df[df["date"] > d0].reset_index(drop=True)
    if after.empty:
        return None
    entry = after.iloc[0]["open"]
    last = after.iloc[-1]
    high = after["high"].max()
    high_idx = after["high"].idxmax()
    high_date = after.loc[high_idx, "date"].date()

    full = df.copy()
    full["ema60"] = full["close"].ewm(span=60, adjust=False).mean()
    full["ema120"] = full["close"].ewm(span=120, adjust=False).mean()
    last_full = full.iloc[-1]
    cur = last_full["close"]

    cum = cur / entry - 1.0
    drawdown = cur / high - 1.0
    dist_ema60 = cur / last_full["ema60"] - 1.0
    dist_ema120 = cur / last_full["ema120"] - 1.0

    # 简易 B1 代理：累计有涨 + 回调 >= 12% + 接近 EMA60（±5%）
    b1_signal = (cum > 0.1) and (drawdown <= -0.12) and (-0.05 <= dist_ema60 <= 0.05)

    return {
        "index_code": idx,
        "stock_code": code,
        "stock_name": name,
        "industry": industry,
        "entry_open_20251216": round(entry, 2),
        "high_after": round(high, 2),
        "high_date": str(high_date),
        "current_close": round(cur, 2),
        "cum_return": round(cum, 4),
        "from_high_drawdown": round(drawdown, 4),
        "dist_ema60": round(dist_ema60, 4),
        "dist_ema120": round(dist_ema120, 4),
        "B1_proxy": "Y" if b1_signal else "",
    }


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    adds = fetch_recent_additions()
    print(f"2025-12-15 调入合集（去重 {len(adds)} 只）", file=sys.stderr)
    rows = []
    for _, r in adds.iterrows():
        row = scan_one(r["样本代码"], r["样本简称"], r["所属行业"], r["index_code"])
        if row:
            rows.append(row)
    df = pd.DataFrame(rows).sort_values("cum_return", ascending=False)
    df.to_csv(OUT, sep="\t", index=False)
    print(f"saved -> {OUT}", file=sys.stderr)
    print("\n=== 2025-12-15 调入股当前状态（按累计收益降序）===")
    print(df.to_string(index=False))
    print()
    print("=== B1 入场位代理命中 ===")
    hit = df[df["B1_proxy"] == "Y"]
    if hit.empty:
        print("(暂无)")
    else:
        print(hit[["stock_code", "stock_name", "cum_return",
                  "from_high_drawdown", "dist_ema60"]].to_string(index=False))


if __name__ == "__main__":
    main()
