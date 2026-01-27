"""Sector/board data fetching module.

Fetches industry and concept board data:
- Industry boards (行业板块): e.g., 银行, 房地产, 医药生物
- Concept boards (概念板块): e.g., 人工智能, 新能源汽车

Data source: akshare (东方财富)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd

from mytrading.io_utils import ensure_dir
from mytrading.market_data.paths import MarketDataPaths, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso


SectorSource = Literal["cache", "akshare"]


def _read_csv(path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig", dtype=str)


def _write_csv(path, df: pd.DataFrame) -> None:
    ensure_dir(path.parent)
    df.to_csv(path, index=False, encoding="utf-8-sig")


@dataclass(frozen=True)
class Industry:
    """Industry board info."""
    code: str
    name: str


@dataclass(frozen=True)
class Concept:
    """Concept board info."""
    code: str
    name: str


@dataclass(frozen=True)
class StockSectors:
    """Sectors that a stock belongs to."""
    code: str
    industries: list[Industry]
    concepts: list[Concept]


def fetch_industry_list(
    *,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
) -> tuple[list[Industry], SectorSource]:
    """Fetch list of industry boards.

    Args:
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache

    Returns:
        Tuple of (list of Industry, source)
    """
    cache_path = paths.industry_list_path

    # Check cache
    if cache_path.exists() and not force_refresh:
        df = _read_csv(cache_path)
        if {"code", "name"}.issubset(df.columns) and not df.empty:
            items = [Industry(code=str(r["code"]), name=str(r["name"])) for _, r in df.iterrows()]
            return items, "cache"

    # Fetch from akshare
    import akshare as ak

    raw = ak.stock_board_industry_name_em()

    # Standardize columns
    col_map = {
        "板块代码": "code",
        "板块名称": "name",
    }
    raw = raw.rename(columns=col_map)

    df = raw[["code", "name"]].drop_duplicates().sort_values("code").reset_index(drop=True)

    # Save to cache
    _write_csv(cache_path, df)

    # Record provenance
    prov.record(
        "sector/industry/list",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
        },
    )

    items = [Industry(code=str(r["code"]), name=str(r["name"])) for _, r in df.iterrows()]
    return items, "akshare"


def fetch_concept_list(
    *,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
) -> tuple[list[Concept], SectorSource]:
    """Fetch list of concept boards.

    Args:
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache

    Returns:
        Tuple of (list of Concept, source)
    """
    cache_path = paths.concept_list_path

    # Check cache
    if cache_path.exists() and not force_refresh:
        df = _read_csv(cache_path)
        if {"code", "name"}.issubset(df.columns) and not df.empty:
            items = [Concept(code=str(r["code"]), name=str(r["name"])) for _, r in df.iterrows()]
            return items, "cache"

    # Fetch from akshare
    import akshare as ak

    raw = ak.stock_board_concept_name_em()

    # Standardize columns
    col_map = {
        "板块代码": "code",
        "板块名称": "name",
    }
    raw = raw.rename(columns=col_map)

    df = raw[["code", "name"]].drop_duplicates().sort_values("code").reset_index(drop=True)

    # Save to cache
    _write_csv(cache_path, df)

    # Record provenance
    prov.record(
        "sector/concept/list",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "rows": int(len(df)),
        },
    )

    items = [Concept(code=str(r["code"]), name=str(r["name"])) for _, r in df.iterrows()]
    return items, "akshare"


def fetch_industry_constituents(
    *,
    industry: Industry | str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
) -> tuple[list[str], SectorSource]:
    """Fetch constituent stocks of an industry board.

    Args:
        industry: Industry instance or industry name (e.g., "银行")
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache

    Returns:
        Tuple of (list of stock codes, source)
    """
    if isinstance(industry, Industry):
        industry_name = industry.name
        industry_code = industry.code
    else:
        industry_name = str(industry)
        industry_code = industry_name  # Use name as code for path

    cache_path = paths.industry_constituents_path(industry_code=industry_code)

    # Check cache
    if cache_path.exists() and not force_refresh:
        df = _read_csv(cache_path)
        if "code" in df.columns and not df.empty:
            codes = [normalize_cn_equity_code(str(c)) for c in df["code"].tolist()]
            return codes, "cache"

    # Fetch from akshare
    import akshare as ak

    raw = ak.stock_board_industry_cons_em(symbol=industry_name)

    if raw is None or raw.empty:
        return [], "akshare"

    # Extract stock codes
    code_col = "代码" if "代码" in raw.columns else raw.columns[0]
    codes = [normalize_cn_equity_code(str(c)) for c in raw[code_col].tolist()]

    # Save to cache
    df = pd.DataFrame({"code": codes})
    if "名称" in raw.columns:
        df["name"] = raw["名称"].tolist()
    _write_csv(cache_path, df)

    # Record provenance
    prov.record(
        f"sector/industry/constituents/{industry_code}",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "industry_name": industry_name,
            "count": len(codes),
        },
    )

    return codes, "akshare"


def fetch_concept_constituents(
    *,
    concept: Concept | str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
) -> tuple[list[str], SectorSource]:
    """Fetch constituent stocks of a concept board.

    Args:
        concept: Concept instance or concept name (e.g., "人工智能")
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache

    Returns:
        Tuple of (list of stock codes, source)
    """
    if isinstance(concept, Concept):
        concept_name = concept.name
        concept_code = concept.code
    else:
        concept_name = str(concept)
        concept_code = concept_name

    cache_path = paths.concept_constituents_path(concept_code=concept_code)

    # Check cache
    if cache_path.exists() and not force_refresh:
        df = _read_csv(cache_path)
        if "code" in df.columns and not df.empty:
            codes = [normalize_cn_equity_code(str(c)) for c in df["code"].tolist()]
            return codes, "cache"

    # Fetch from akshare
    import akshare as ak

    raw = ak.stock_board_concept_cons_em(symbol=concept_name)

    if raw is None or raw.empty:
        return [], "akshare"

    # Extract stock codes
    code_col = "代码" if "代码" in raw.columns else raw.columns[0]
    codes = [normalize_cn_equity_code(str(c)) for c in raw[code_col].tolist()]

    # Save to cache
    df = pd.DataFrame({"code": codes})
    if "名称" in raw.columns:
        df["name"] = raw["名称"].tolist()
    _write_csv(cache_path, df)

    # Record provenance
    prov.record(
        f"sector/concept/constituents/{concept_code}",
        {
            "source": "akshare",
            "fetched_at_utc": utc_now_iso(),
            "concept_name": concept_name,
            "count": len(codes),
        },
    )

    return codes, "akshare"


def fetch_stock_sectors(
    *,
    code: str,
    paths: MarketDataPaths,
    prov: ProvenanceStore,
    force_refresh: bool = False,
) -> StockSectors:
    """Get all sectors (industries and concepts) that a stock belongs to.

    Note: This requires iterating through all sector constituents,
    which can be slow. Consider caching the reverse mapping.

    Args:
        code: Stock code (6 digits)
        paths: MarketDataPaths instance
        prov: ProvenanceStore instance
        force_refresh: If True, ignore cache

    Returns:
        StockSectors instance with industries and concepts
    """
    code = normalize_cn_equity_code(code)

    industries_found: list[Industry] = []
    concepts_found: list[Concept] = []

    # Check industries
    industry_list, _ = fetch_industry_list(paths=paths, prov=prov, force_refresh=force_refresh)
    for industry in industry_list:
        try:
            constituents, _ = fetch_industry_constituents(
                industry=industry, paths=paths, prov=prov, force_refresh=force_refresh
            )
            if code in constituents:
                industries_found.append(industry)
        except Exception:
            continue

    # Check concepts
    concept_list, _ = fetch_concept_list(paths=paths, prov=prov, force_refresh=force_refresh)
    for concept in concept_list:
        try:
            constituents, _ = fetch_concept_constituents(
                concept=concept, paths=paths, prov=prov, force_refresh=force_refresh
            )
            if code in constituents:
                concepts_found.append(concept)
        except Exception:
            continue

    return StockSectors(code=code, industries=industries_found, concepts=concepts_found)
