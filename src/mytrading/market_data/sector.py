"""Sector/board data fetching — industry and concept boards from akshare."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Literal

import pandas as pd

from mytrading.market_data.csv_io import read_csv, write_csv
from mytrading.market_data.paths import MarketDataPaths, normalize_cn_equity_code
from mytrading.market_data.provenance import ProvenanceStore, utc_now_iso

SectorSource = Literal["cache", "akshare"]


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





def _fetch_board_list_generic(
    *,
    cache_path,
    ak_func: Callable[[], pd.DataFrame],
    item_cls: type,
    prov_key: str,
    prov: ProvenanceStore,
    force_refresh: bool,
) -> tuple[list, SectorSource]:
    """Generic fetch for board list (industry or concept)."""
    if cache_path.exists() and not force_refresh:
        df = read_csv(cache_path, dtype=str)
        if {"code", "name"}.issubset(df.columns) and not df.empty:
            items = [item_cls(code=str(r["code"]), name=str(r["name"])) for _, r in df.iterrows()]
            return items, "cache"

    raw = ak_func()
    raw = raw.rename(columns={"板块代码": "code", "板块名称": "name"})
    df = raw[["code", "name"]].drop_duplicates().sort_values("code").reset_index(drop=True)
    write_csv(cache_path, df)

    prov.record(prov_key, {
        "source": "akshare", "fetched_at_utc": utc_now_iso(), "rows": int(len(df)),
    })
    items = [item_cls(code=str(r["code"]), name=str(r["name"])) for _, r in df.iterrows()]
    return items, "akshare"


def _fetch_board_constituents_generic(
    *,
    board_name: str,
    board_code: str,
    cache_path,
    ak_func: Callable[[str], pd.DataFrame],
    prov_key: str,
    prov: ProvenanceStore,
    force_refresh: bool,
) -> tuple[list[str], SectorSource]:
    """Generic fetch for board constituents (industry or concept)."""
    if cache_path.exists() and not force_refresh:
        df = read_csv(cache_path, dtype=str)
        if "code" in df.columns and not df.empty:
            return [normalize_cn_equity_code(str(c)) for c in df["code"].tolist()], "cache"

    raw = ak_func(symbol=board_name)
    if raw is None or raw.empty:
        return [], "akshare"

    code_col = "代码" if "代码" in raw.columns else raw.columns[0]
    codes = [normalize_cn_equity_code(str(c)) for c in raw[code_col].tolist()]

    df = pd.DataFrame({"code": codes})
    if "名称" in raw.columns:
        df["name"] = raw["名称"].tolist()
    write_csv(cache_path, df)

    prov.record(prov_key, {
        "source": "akshare", "fetched_at_utc": utc_now_iso(),
        "board_name": board_name, "count": len(codes),
    })
    return codes, "akshare"





def fetch_industry_list(
    *, paths: MarketDataPaths, prov: ProvenanceStore, force_refresh: bool = False,
) -> tuple[list[Industry], SectorSource]:
    """Fetch list of industry boards."""
    import akshare as ak
    return _fetch_board_list_generic(
        cache_path=paths.industry_list_path, ak_func=ak.stock_board_industry_name_em,
        item_cls=Industry, prov_key="sector/industry/list",
        prov=prov, force_refresh=force_refresh,
    )


def fetch_concept_list(
    *, paths: MarketDataPaths, prov: ProvenanceStore, force_refresh: bool = False,
) -> tuple[list[Concept], SectorSource]:
    """Fetch list of concept boards."""
    import akshare as ak
    return _fetch_board_list_generic(
        cache_path=paths.concept_list_path, ak_func=ak.stock_board_concept_name_em,
        item_cls=Concept, prov_key="sector/concept/list",
        prov=prov, force_refresh=force_refresh,
    )


def fetch_industry_constituents(
    *, industry: Industry | str, paths: MarketDataPaths,
    prov: ProvenanceStore, force_refresh: bool = False,
) -> tuple[list[str], SectorSource]:
    """Fetch constituent stocks of an industry board."""
    import akshare as ak
    if isinstance(industry, Industry):
        name, code = industry.name, industry.code
    else:
        name = code = str(industry)
    return _fetch_board_constituents_generic(
        board_name=name, board_code=code,
        cache_path=paths.industry_constituents_path(industry_code=code),
        ak_func=ak.stock_board_industry_cons_em,
        prov_key=f"sector/industry/constituents/{code}",
        prov=prov, force_refresh=force_refresh,
    )


def fetch_concept_constituents(
    *, concept: Concept | str, paths: MarketDataPaths,
    prov: ProvenanceStore, force_refresh: bool = False,
) -> tuple[list[str], SectorSource]:
    """Fetch constituent stocks of a concept board."""
    import akshare as ak
    if isinstance(concept, Concept):
        name, code = concept.name, concept.code
    else:
        name = code = str(concept)
    return _fetch_board_constituents_generic(
        board_name=name, board_code=code,
        cache_path=paths.concept_constituents_path(concept_code=code),
        ak_func=ak.stock_board_concept_cons_em,
        prov_key=f"sector/concept/constituents/{code}",
        prov=prov, force_refresh=force_refresh,
    )


def fetch_stock_sectors(
    *, code: str, paths: MarketDataPaths,
    prov: ProvenanceStore, force_refresh: bool = False,
) -> StockSectors:
    """Get all sectors (industries and concepts) that a stock belongs to."""
    code = normalize_cn_equity_code(code)
    industries_found: list[Industry] = []
    concepts_found: list[Concept] = []

    industry_list, _ = fetch_industry_list(paths=paths, prov=prov, force_refresh=force_refresh)
    for ind in industry_list:
        try:
            constituents, _ = fetch_industry_constituents(
                industry=ind, paths=paths, prov=prov, force_refresh=force_refresh,
            )
            if code in constituents:
                industries_found.append(ind)
        except Exception:
            continue

    concept_list, _ = fetch_concept_list(paths=paths, prov=prov, force_refresh=force_refresh)
    for con in concept_list:
        try:
            constituents, _ = fetch_concept_constituents(
                concept=con, paths=paths, prov=prov, force_refresh=force_refresh,
            )
            if code in constituents:
                concepts_found.append(con)
        except Exception:
            continue

    return StockSectors(code=code, industries=industries_found, concepts=concepts_found)
