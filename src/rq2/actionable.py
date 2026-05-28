from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from rq2.event_study import compute_event_returns
from rq2.industry_alpha import PROFILE_PATH, annotate_candidates_with_tier
from rq2.kline_loader import DEFAULT_MYTRADING_DATA_ROOT, load_index_kline, load_stock_kline


MEDIAN_ALPHA_60D = 0.0245
ALPHA_CONSUMED_FRACTION = 0.8


def build_actionable_candidates(
    candidates: pd.DataFrame,
    *,
    run_date: date,
    data_root: Path = DEFAULT_MYTRADING_DATA_ROOT,
    profile_path: Path = PROFILE_PATH,
    sector_cache_dir: Path | None = None,
) -> pd.DataFrame:
    if candidates is None or candidates.empty:
        return pd.DataFrame()

    annotated = annotate_candidates_with_tier(
        candidates,
        profile_path=profile_path,
        data_root=data_root,
        sector_cache_dir=sector_cache_dir,
    )

    index_df = load_index_kline(data_root=data_root)
    rows: list[dict] = []
    for _, row in annotated.iterrows():
        code = str(row["stock_code"]).zfill(6)
        ann_date = pd.to_datetime(row.get("latest_announcement_date"), errors="coerce")
        days_since = _days_since(ann_date, run_date)
        current_excess = _compute_current_excess(code, ann_date, index_df, data_root, run_date)
        tier = str(row.get("industry_alpha_tier", "weak"))
        score = int(row.get("confirmation_score", 0) or 0)
        pe_pct = _safe_float(row.get("pe_3y_percentile"))
        expected_remaining = max(
            MEDIAN_ALPHA_60D - (current_excess if current_excess is not None else 0.0), 0.0
        )
        recommendation = _decide_recommendation(
            tier=tier, score=score, days_since=days_since,
            current_excess=current_excess, pe_pct=pe_pct,
        )
        rows.append({
            **{k: row[k] for k in row.index if k in _BASE_COLUMNS},
            "industry_alpha_tier": tier,
            "days_since_announcement": days_since,
            "current_excess": current_excess,
            "expected_remaining_alpha_median": expected_remaining,
            "pe_3y_percentile": pe_pct,
            "recommendation": recommendation,
        })
    return pd.DataFrame(rows)


def _days_since(ann_date: pd.Timestamp | None, run_date: date) -> int | None:
    if ann_date is None or pd.isna(ann_date):
        return None
    return (pd.Timestamp(run_date) - ann_date.normalize()).days


def _compute_current_excess(
    code: str,
    ann_date: pd.Timestamp | None,
    index_df: pd.DataFrame,
    data_root: Path,
    run_date: date,
) -> float | None:
    if ann_date is None or pd.isna(ann_date):
        return None
    stock_df = load_stock_kline(code, data_root=data_root)
    if stock_df.empty or index_df.empty:
        return None
    s_after = stock_df[stock_df["date"] >= ann_date].reset_index(drop=True)
    s_until = s_after[s_after["date"] <= pd.Timestamp(run_date)]
    i_after = index_df[index_df["date"] >= ann_date].reset_index(drop=True)
    i_until = i_after[i_after["date"] <= pd.Timestamp(run_date)]
    if s_until.empty or i_until.empty or len(s_until) < 2:
        return None
    s_base = float(s_until.iloc[0]["close"])
    s_last = float(s_until.iloc[-1]["close"])
    i_base = float(i_until.iloc[0]["close"])
    i_last = float(i_until.iloc[-1]["close"])
    return (s_last / s_base - 1.0) - (i_last / i_base - 1.0)


def _decide_recommendation(
    *,
    tier: str,
    score: int,
    days_since: int | None,
    current_excess: float | None,
    pe_pct: float | None,
) -> str:
    days = days_since if days_since is not None else 9999
    if current_excess is not None and current_excess >= MEDIAN_ALPHA_60D * ALPHA_CONSUMED_FRACTION:
        return "alpha_consumed"
    if days > 60:
        return "alpha_consumed"
    if tier == "weak":
        return "pass"
    if tier == "strong" and score >= 3 and days <= 30 and (pe_pct is None or pe_pct < 70):
        return "strong_buy"
    if tier in ("strong", "medium") and (days <= 60 or score >= 2):
        return "watch"
    return "pass"


def _safe_float(value) -> float | None:
    if value is None or pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


_BASE_COLUMNS = {
    "stock_code", "stock_name", "industry", "industry_confirmed",
    "latest_announcement_date", "latest_announcement_title",
    "confirmation_score", "gross_margin_rising", "revenue_growing",
    "dnrnp_growing", "ocf_healthy", "last_close", "pe_ttm",
}


def write_actionable_outputs(
    actionable: pd.DataFrame,
    output_dir: Path,
    run_date: date,
) -> Path:
    run_dir = Path(output_dir) / run_date.strftime("%Y-%m-%d")
    run_dir.mkdir(parents=True, exist_ok=True)
    csv_path = run_dir / "actionable_candidates.csv"
    actionable.to_csv(csv_path, index=False, encoding="utf-8-sig")
    return csv_path
