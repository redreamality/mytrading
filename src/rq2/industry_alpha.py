from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from rq2.kline_loader import DEFAULT_MYTRADING_DATA_ROOT
from rq2.sector_index import build_stock_to_industry_map, lookup_industry


PROFILE_PATH = Path("data/announcements/cn-equity/price_hike/industry_alpha_profile.csv")


def build_industry_alpha_profile(
    samples_df: pd.DataFrame,
    sector_cache_dir: Path,
    *,
    output_path: Path = PROFILE_PATH,
) -> pd.DataFrame:
    if samples_df is None or samples_df.empty:
        return pd.DataFrame()

    mapping = build_stock_to_industry_map(sector_cache_dir)
    df = samples_df.copy()
    df["industry"] = df["stock_code"].astype(str).map(lambda c: lookup_industry(c, mapping))
    df["excess_60d"] = pd.to_numeric(df.get("excess_60d"), errors="coerce")

    grouped = df.dropna(subset=["excess_60d"]).groupby("industry")
    rows: list[dict] = []
    for industry, g in grouped:
        n = len(g)
        if n < 1:
            continue
        s = g["excess_60d"]
        mean = float(s.mean())
        median = float(s.median())
        win_rate = float((s > 0).mean())
        std = float(s.std(ddof=1)) if n > 1 else 0.0
        t_stat = mean / (std / math.sqrt(n)) if std > 0 else None
        rows.append({
            "industry": industry,
            "count": n,
            "mean_excess_60d": mean,
            "median_excess_60d": median,
            "win_rate_60d": win_rate,
            "t_stat_60d": t_stat,
            "tier": _classify_tier(n, t_stat, win_rate),
        })

    profile = pd.DataFrame(rows).sort_values(
        ["tier", "t_stat_60d"], ascending=[True, False], na_position="last"
    ).reset_index(drop=True)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    profile.to_csv(output_path, index=False, encoding="utf-8-sig")
    return profile


def _classify_tier(n: int, t_stat: float | None, win_rate: float) -> str:
    if t_stat is None:
        return "weak"
    if n >= 10 and t_stat >= 3.0 and win_rate >= 0.60:
        return "strong"
    if n >= 5 and t_stat >= 2.0 and win_rate >= 0.55:
        return "medium"
    return "weak"


def load_industry_tier_map(profile_path: Path = PROFILE_PATH) -> dict[str, str]:
    if not Path(profile_path).exists():
        return {}
    df = pd.read_csv(profile_path, encoding="utf-8-sig")
    return dict(zip(df["industry"].astype(str), df["tier"].astype(str)))


def annotate_candidates_with_tier(
    candidates: pd.DataFrame,
    *,
    profile_path: Path = PROFILE_PATH,
    data_root: Path = DEFAULT_MYTRADING_DATA_ROOT,
    sector_cache_dir: Path | None = None,
) -> pd.DataFrame:
    if candidates is None or candidates.empty:
        result = candidates.copy() if candidates is not None else pd.DataFrame()
        result["industry_alpha_tier"] = []
        return result

    if "industry" not in candidates.columns or candidates["industry"].eq("未知").all():
        if sector_cache_dir is not None:
            mapping = build_stock_to_industry_map(Path(sector_cache_dir))
            candidates = candidates.copy()
            candidates["industry"] = candidates["stock_code"].astype(str).map(
                lambda c: lookup_industry(c, mapping)
            )

    tier_map = load_industry_tier_map(profile_path)
    candidates = candidates.copy()
    candidates["industry_alpha_tier"] = candidates["industry"].astype(str).map(
        lambda ind: tier_map.get(ind, "weak")
    )
    return candidates
