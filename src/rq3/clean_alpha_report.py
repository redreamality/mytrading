"""从 master_table 复算干净的结论表(信号×horizon alpha / 拉伸衰减 / 按年 OOS / 可操作组合)。

锚点已在 forward_returns 层加 gap guard 杜绝 look-ahead, 故此处只需对非空 excess 行做统计。
CLI: python -m rq3.clean_alpha_report  -> 写 4 张 csv 到 master_table 同目录并打印 markdown。
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import pandas as pd

SIGNAL_COLS = [
    "sig_pnl_quantity_price_dual",
    "sig_single_q_gm_inflection",
    "sig_single_q_dnrnp_acceleration",
    "sig_operating_leverage_proxy",
    "sig_contract_liabilities_surge",
    "sig_inventory_cycle_inflection",
    "sig_capex_capacity_expansion",
    "sig_ocf_quality_gate",
]
HORIZONS = ["excess_60d", "excess_120d", "excess_240d", "excess_480d", "excess_720d"]
FRESH_BUCKETS = ["Q1_fresh", "Q2_moderate"]
PRIMARY_SIGNAL = "sig_pnl_quantity_price_dual"
DEFAULT_TABLE = Path("research/rq3/output/2026-05-29/master_table.csv")


def _describe(series: pd.Series, label: str, horizon: str) -> dict:
    s = pd.to_numeric(series, errors="coerce").dropna()
    n = len(s)
    if n == 0:
        return {"group": label, "horizon": horizon, "n": 0,
                "mean": None, "median": None, "win_rate": None, "t_stat": None}
    mean = float(s.mean())
    std = float(s.std(ddof=1)) if n > 1 else 0.0
    t = mean / (std / math.sqrt(n)) if std > 0 else None
    return {"group": label, "horizon": horizon, "n": n, "mean": mean,
            "median": float(s.median()), "win_rate": float((s > 0).mean()), "t_stat": t}


def signal_alpha_table(df: pd.DataFrame) -> pd.DataFrame:
    any_sig = df[SIGNAL_COLS].any(axis=1)
    rows: list[dict] = []
    for h in HORIZONS:
        for col in SIGNAL_COLS:
            rows.append(_describe(df.loc[df[col] == True, h], col.replace("sig_", ""), h))
        rows.append(_describe(df.loc[any_sig, h], "any_signal", h))
        rows.append(_describe(df.loc[~any_sig, h], "no_signal_control", h))
    return pd.DataFrame(rows)


def stretch_decay_table(df: pd.DataFrame, signal: str = PRIMARY_SIGNAL) -> pd.DataFrame:
    sub = df[df[signal] == True]
    rows: list[dict] = []
    for h in HORIZONS:
        for bucket in ["Q1_fresh", "Q2_moderate", "Q3_extended", "Q4_overstretched"]:
            rows.append(_describe(sub.loc[sub["stretch_bucket"] == bucket, h], bucket, h))
    return pd.DataFrame(rows)


def oos_by_year_table(df: pd.DataFrame, signal: str = PRIMARY_SIGNAL,
                      horizon: str = "excess_240d") -> pd.DataFrame:
    sub = df[df[signal] == True]
    rows = [_describe(g[horizon], str(int(y)), horizon)
            for y, g in sub.groupby("anchor_year")]
    return pd.DataFrame(rows)


def actionable_combo_table(df: pd.DataFrame, signal: str = PRIMARY_SIGNAL) -> pd.DataFrame:
    fresh = df[(df[signal] == True) & (df["stretch_bucket"].isin(FRESH_BUCKETS))]
    over = df[(df[signal] == True) & (df["stretch_bucket"] == "Q4_overstretched")]
    rows: list[dict] = []
    for h in HORIZONS:
        rows.append(_describe(fresh[h], "pnl_dual_fresh+moderate", h))
        rows.append(_describe(over[h], "pnl_dual_overstretched(对照)", h))
    return pd.DataFrame(rows)


def _md(df: pd.DataFrame) -> str:
    show = df.copy()
    for c in ("mean", "median", "win_rate"):
        if c in show:
            show[c] = show[c].map(lambda v: "-" if pd.isna(v) else f"{v * 100:.2f}%")
    if "t_stat" in show:
        show["t_stat"] = show["t_stat"].map(lambda v: "-" if pd.isna(v) else f"{v:.2f}")
    return show.to_markdown(index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="rq3 干净 alpha 结论表")
    parser.add_argument("--table", type=Path, default=DEFAULT_TABLE)
    args = parser.parse_args()

    usecols = ["anchor_year", "industry", "stretch_bucket"] + SIGNAL_COLS + HORIZONS
    df = pd.read_csv(args.table, usecols=usecols)
    out_dir = args.table.parent

    clean = df["excess_240d"].notna().sum()
    print(f"## 总览\n- 行数 {len(df)}; 有 D+240 收益(clean) {clean} ({clean / len(df) * 100:.1f}%)\n")

    tables = {
        "clean_signal_alpha": signal_alpha_table(df),
        "clean_stretch_decay": stretch_decay_table(df),
        "clean_oos_by_year": oos_by_year_table(df),
        "clean_actionable_combo": actionable_combo_table(df),
    }
    for name, tbl in tables.items():
        tbl.to_csv(out_dir / f"{name}.csv", index=False, encoding="utf-8-sig")
        print(f"\n## {name}\n\n{_md(tbl)}\n")


if __name__ == "__main__":
    main()
