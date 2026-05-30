from __future__ import annotations

import math
from datetime import timedelta
from pathlib import Path

import pandas as pd

from rq2.industry_alpha import _classify_tier
from rq2.kline_loader import DEFAULT_MYTRADING_DATA_ROOT
from rq2.sector_index import build_stock_to_industry_map, lookup_industry
from rq2.sources.akshare_financials import check_earnings_confirmation


REPORT_PUBLICATION_LAG_DAYS = 60
FOLD_OOS_YEARS = (2020, 2021, 2022, 2023, 2024)


def load_financials_cache(cache_dir: Path) -> dict[str, pd.DataFrame]:
    out: dict[str, pd.DataFrame] = {}
    cache_dir = Path(cache_dir)
    if not cache_dir.exists():
        return out
    for csv in cache_dir.glob("*.csv"):
        try:
            df = pd.read_csv(csv, parse_dates=["report_period"])
            out[csv.stem] = df
        except Exception:
            continue
    return out


def slice_financials_at(fin_df: pd.DataFrame, anchor: pd.Timestamp, n_quarters: int = 6) -> pd.DataFrame:
    if fin_df.empty:
        return fin_df
    cutoff = anchor - timedelta(days=REPORT_PUBLICATION_LAG_DAYS)
    df = fin_df[fin_df["report_period"] <= cutoff]
    return df.tail(n_quarters)


def compute_score_at(fin_df: pd.DataFrame, anchor: pd.Timestamp) -> int:
    sub = slice_financials_at(fin_df, anchor)
    if sub.empty:
        return 0
    return int(check_earnings_confirmation(sub).get("confirmation_score", 0))


def build_train_tier_map(samples_df: pd.DataFrame, industry_map: dict[str, str]) -> dict[str, str]:
    df = samples_df.copy()
    df["industry"] = df["stock_code"].astype(str).map(lambda c: lookup_industry(c, industry_map))
    df["excess_60d"] = pd.to_numeric(df.get("excess_60d"), errors="coerce")
    df = df.dropna(subset=["excess_60d"])
    if df.empty:
        return {}
    rows: list[dict] = []
    for industry, g in df.groupby("industry"):
        s = g["excess_60d"]
        n = len(s)
        mean = float(s.mean())
        std = float(s.std(ddof=1)) if n > 1 else 0.0
        t = mean / (std / math.sqrt(n)) if std > 0 else None
        rows.append({
            "industry": industry, "count": n,
            "win_rate": float((s > 0).mean()),
            "t_stat": t,
        })
    tier_map: dict[str, str] = {}
    for row in rows:
        tier_map[row["industry"]] = _classify_tier(row["count"], row["t_stat"], row["win_rate"])
    return tier_map


def replay_oos_fold(
    samples_df: pd.DataFrame,
    oos_year: int,
    financials_cache: dict[str, pd.DataFrame],
    industry_map: dict[str, str],
) -> pd.DataFrame:
    samples_df = samples_df.copy()
    samples_df["announcement_date"] = pd.to_datetime(samples_df["announcement_date"])
    train_mask = samples_df["announcement_date"].dt.year < oos_year
    oos_mask = samples_df["announcement_date"].dt.year == oos_year
    train = samples_df[train_mask]
    oos = samples_df[oos_mask]
    if oos.empty or train.empty:
        return pd.DataFrame()

    tier_map = build_train_tier_map(train, industry_map)
    rows = []
    for _, row in oos.iterrows():
        code = str(row["stock_code"]).zfill(6)
        fin_df = financials_cache.get(code, pd.DataFrame())
        score = compute_score_at(fin_df, row["announcement_date"]) if not fin_df.empty else 0
        industry = lookup_industry(code, industry_map)
        tier = tier_map.get(industry, "weak")
        rows.append({
            "oos_year": oos_year,
            "announcement_date": row["announcement_date"].strftime("%Y-%m-%d"),
            "stock_code": code,
            "industry": industry,
            "tier_at_train": tier,
            "score_at_announcement": score,
            "excess_60d": row.get("excess_60d"),
        })
    return pd.DataFrame(rows)


def run_strict_walkforward(
    samples_df: pd.DataFrame,
    *,
    financials_cache_dir: Path,
    sector_cache_dir: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    fin_cache = load_financials_cache(financials_cache_dir)
    industry_map = build_stock_to_industry_map(Path(sector_cache_dir))
    fold_dfs = [
        replay_oos_fold(samples_df, year, fin_cache, industry_map)
        for year in FOLD_OOS_YEARS
    ]
    all_oos = pd.concat([d for d in fold_dfs if not d.empty], ignore_index=True)
    summary = _summarize_oos(all_oos)
    return all_oos, summary


def _summarize_oos(oos_df: pd.DataFrame) -> pd.DataFrame:
    if oos_df.empty:
        return pd.DataFrame()
    rows: list[dict] = []
    # by score
    for sc in (4, 3, 2, 1, 0):
        sub = oos_df[oos_df["score_at_announcement"] == sc]
        rows.append(_describe(sub["excess_60d"], f"score={sc}"))
    # tier × score=2 (sweet spot focus)
    for tier in ("strong", "medium", "weak"):
        sub = oos_df[(oos_df["tier_at_train"] == tier) & (oos_df["score_at_announcement"] == 2)]
        rows.append(_describe(sub["excess_60d"], f"tier={tier} × score=2"))
    rows.append(_describe(oos_df["excess_60d"], "ALL_OOS"))
    for year in FOLD_OOS_YEARS:
        sub = oos_df[oos_df["oos_year"] == year]
        rows.append(_describe(sub["excess_60d"], f"year={year}"))
    return pd.DataFrame(rows)


def _describe(series: pd.Series, label: str) -> dict:
    s = pd.to_numeric(series, errors="coerce").dropna()
    n = len(s)
    if n == 0:
        return {"group": label, "n": 0, "mean": None, "median": None,
                "win_rate": None, "t_stat": None}
    mean = float(s.mean())
    std = float(s.std(ddof=1)) if n > 1 else 0.0
    t = mean / (std / math.sqrt(n)) if std > 0 else None
    return {
        "group": label, "n": n,
        "mean": mean, "median": float(s.median()),
        "win_rate": float((s > 0).mean()), "t_stat": t,
    }


def render_strict_md(oos_df: pd.DataFrame, summary_df: pd.DataFrame) -> str:
    lines = [
        "# 严格滚动 walk-forward 验证 (OOS)",
        "",
        "5 fold: 2017~Y-1 训练 → Y 测试，Y ∈ {2020, 2021, 2022, 2023, 2024}。",
        "tier 由训练集 (年 < oos_year) 重新计算，score 由公告日 D-60d 之前的财报算（无 look-ahead）。",
        "",
        "## OOS 各分组 D+60 alpha",
        "",
        "| 分组 | N | mean | median | win | t |",
        "|---|---|---|---|---|---|",
    ]
    for _, r in summary_df.iterrows():
        lines.append(
            f"| {r['group']} | {r['n']} | {_pct(r['mean'])} | {_pct(r['median'])} | "
            f"{_pct(r['win_rate'])} | {_num(r['t_stat'])} |"
        )
    return "\n".join(lines)


def _pct(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return f"{float(v) * 100:.2f}%"


def _num(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return f"{float(v):.2f}"
