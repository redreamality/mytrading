from __future__ import annotations

import math
import time
from datetime import timedelta
from pathlib import Path

import pandas as pd

from rq2.actionable import MEDIAN_ALPHA_60D, _decide_recommendation
from rq2.industry_alpha import load_industry_tier_map
from rq2.sector_index import build_stock_to_industry_map, lookup_industry
from rq2.sources.akshare_financials import (
    check_earnings_confirmation,
    fetch_quarterly_financials,
)


REPORT_PUBLICATION_LAG_DAYS = 60


def build_historical_financials_cache(
    stock_codes: list[str],
    cache_dir: Path,
    *,
    lookback_quarters: int = 40,
) -> dict[str, pd.DataFrame]:
    cache_dir = Path(cache_dir) / "financials_history"
    cache_dir.mkdir(parents=True, exist_ok=True)
    history: dict[str, pd.DataFrame] = {}
    for code in stock_codes:
        cache_path = cache_dir / f"{code}.csv"
        if cache_path.exists():
            df = pd.read_csv(cache_path, parse_dates=["report_period"])
        else:
            df = fetch_quarterly_financials(code, lookback_quarters=lookback_quarters)
            if not df.empty:
                df.to_csv(cache_path, index=False, encoding="utf-8-sig")
        history[code] = df
        time.sleep(0.3)
    return history


def replay_funnel(
    announcement_row: pd.Series,
    financials_history: dict[str, pd.DataFrame],
    tier_map: dict[str, str],
    industry_map: dict[str, str],
) -> dict:
    code = str(announcement_row["stock_code"]).zfill(6)
    ann_date = pd.to_datetime(announcement_row["announcement_date"])
    cutoff = ann_date - timedelta(days=REPORT_PUBLICATION_LAG_DAYS)

    fin_df = financials_history.get(code, pd.DataFrame())
    if fin_df.empty:
        score = 0
        confirmation = {"confirmation_score": 0}
    else:
        sliced = fin_df[pd.to_datetime(fin_df["report_period"]) <= cutoff].tail(6)
        confirmation = check_earnings_confirmation(sliced) if not sliced.empty else {"confirmation_score": 0}
        score = int(confirmation.get("confirmation_score", 0))

    industry = lookup_industry(code, industry_map)
    tier = tier_map.get(industry, "weak")
    excess_60d = announcement_row.get("excess_60d")
    days_since_proxy = 0
    pe_pct = None
    recommendation = _decide_recommendation(
        tier=tier, score=score, days_since=days_since_proxy,
        current_excess=None, pe_pct=pe_pct,
    )
    return {
        "stock_code": code,
        "announcement_date": ann_date.strftime("%Y-%m-%d"),
        "industry": industry,
        "industry_alpha_tier": tier,
        "score_at_announcement": score,
        "recommendation": recommendation,
        "excess_60d": excess_60d,
    }


def run_walkforward_validation(
    samples_df: pd.DataFrame,
    cache_dir: Path,
    *,
    sector_cache_dir: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    samples_df = samples_df.copy()
    samples_df["stock_code"] = samples_df["stock_code"].astype(str).str.zfill(6)
    unique_codes = sorted(samples_df["stock_code"].unique())
    print(f"[walkforward] fetching financials for {len(unique_codes)} unique stocks...")
    history = build_historical_financials_cache(unique_codes, cache_dir)

    industry_map = build_stock_to_industry_map(Path(sector_cache_dir))
    tier_map = load_industry_tier_map()

    rows = [replay_funnel(row, history, tier_map, industry_map) for _, row in samples_df.iterrows()]
    replay_df = pd.DataFrame(rows)
    summary = _summarize_by_recommendation(replay_df)
    return replay_df, summary


def _summarize_by_recommendation(replay_df: pd.DataFrame) -> pd.DataFrame:
    if replay_df.empty:
        return pd.DataFrame()
    groups: list[dict] = []
    for label, subset in replay_df.groupby("recommendation"):
        groups.append(_summarize_group(subset["excess_60d"], label))
    groups.append(_summarize_group(replay_df["excess_60d"], "ALL"))
    for score in (4, 3, 2, 1, 0):
        sub = replay_df[replay_df["score_at_announcement"] == score]
        if not sub.empty:
            groups.append(_summarize_group(sub["excess_60d"], f"score={score}"))
    return pd.DataFrame(groups)


def _summarize_group(excess_series: pd.Series, label: str) -> dict:
    s = pd.to_numeric(excess_series, errors="coerce").dropna()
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


def render_walkforward_md(replay_df: pd.DataFrame, summary_df: pd.DataFrame) -> str:
    lines = [
        "# 漏斗 walk-forward 验证",
        "",
        "对 N=298 大表每条公告倒推 \"公告日 D 时点跑漏斗会得到什么 recommendation\"，再看 D+60 实际超额。",
        "",
        "**降级方案 2**：Step3 历史财报印证用每只票一次性拉 40 季历史 + 按 D-60d 切片避免 look-ahead。Step6 行业 tier 用全样本算出的 tier，承认 look-ahead 偏差。",
        "",
        "## 各 recommendation 分组 D+60 超额收益",
        "",
        "| 分组 | N | 平均 | 中位数 | 胜率 | t-stat |",
        "|---|---|---|---|---|---|",
    ]
    for _, row in summary_df.iterrows():
        lines.append(
            f"| {row['group']} | {row['n']} | "
            f"{_fmt_pct(row['mean'])} | {_fmt_pct(row['median'])} | "
            f"{_fmt_pct(row['win_rate'])} | {_fmt_num(row['t_stat'])} |"
        )
    lines += ["", "## 候选明细 (Top 20 by excess_60d)", ""]
    if not replay_df.empty:
        top = replay_df.assign(_e=replay_df["excess_60d"].fillna(-9)).sort_values("_e", ascending=False).head(20)
        lines.append(top[["announcement_date", "stock_code", "industry", "score_at_announcement",
                            "recommendation", "excess_60d"]].to_markdown(index=False))
    return "\n".join(lines)


def _fmt_pct(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return f"{float(v) * 100:.2f}%"


def _fmt_num(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return f"{float(v):.2f}"
