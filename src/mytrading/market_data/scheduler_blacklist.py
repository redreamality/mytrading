# ABOUTME: 黑名单管理——加载/保存黑名单，检测退市股票。
"""Blacklist management for delisted or problematic stocks."""
from __future__ import annotations

import json

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import utc_now_iso


def load_blacklist(paths: MarketDataPaths) -> set[str]:
    """Load blacklisted stock codes (delisted, problematic stocks)."""
    blacklist_path = paths.data_root / "blacklist.json"
    try:
        if blacklist_path.exists():
            with open(blacklist_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                codes = data.get("codes", [])
                return {str(c).zfill(6) for c in codes}
    except Exception:
        pass
    return set()


def save_blacklist(paths: MarketDataPaths, codes: set[str], reason: str = "") -> None:
    """Save blacklisted stock codes."""
    blacklist_path = paths.data_root / "blacklist.json"
    try:
        data = {
            "codes": sorted(codes),
            "updated_at": utc_now_iso(),
            "reason": reason or "Delisted or problematic stocks",
        }
        with open(blacklist_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def detect_delisted_stocks(mktcap_df) -> list[str]:
    """Detect delisted stocks from mktcap DataFrame (name contains '退')."""
    if mktcap_df is None or mktcap_df.empty:
        return []
    if "name" not in mktcap_df.columns or "code" not in mktcap_df.columns:
        return []
    mask = mktcap_df["name"].astype(str).str.contains("退", na=False)
    return mktcap_df.loc[mask, "code"].astype(str).str.zfill(6).tolist()
