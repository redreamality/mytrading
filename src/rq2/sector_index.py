from __future__ import annotations

import json
import time
from pathlib import Path

from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.sector import (
    fetch_industry_constituents,
    fetch_industry_list,
)


def build_stock_to_industry_map(
    cache_dir: Path,
    *,
    force_refresh: bool = False,
) -> dict[str, str]:
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    index_path = cache_dir / "sector_index.json"
    if index_path.exists() and not force_refresh:
        loaded = json.loads(index_path.read_text(encoding="utf-8"))
        if "__error__" not in loaded:
            return loaded

    paths = MarketDataPaths(data_root=cache_dir / "_mytrading_sector")
    mapping = _build_from_local_csv(paths)
    if mapping:
        index_path.write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")
        return mapping

    prov = ProvenanceStore(path=paths.provenance_path)
    try:
        industries, _ = fetch_industry_list(paths=paths, prov=prov, force_refresh=force_refresh)
    except Exception as exc:
        index_path.write_text(json.dumps({"__error__": str(exc)}, ensure_ascii=False), encoding="utf-8")
        return {}

    for ind in industries:
        try:
            codes, _ = fetch_industry_constituents(
                industry=ind, paths=paths, prov=prov, force_refresh=force_refresh,
            )
        except Exception:
            continue
        for code in codes:
            mapping.setdefault(code, ind.name)
    index_path.write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")
    return mapping


def _build_from_local_csv(paths: MarketDataPaths) -> dict[str, str]:
    import pandas as pd
    list_path = paths.industry_list_path
    const_dir = paths.sector_constituents_dir / "industry"
    if not list_path.exists() or not const_dir.exists():
        return {}
    ind_list = pd.read_csv(list_path, dtype=str)
    if "code" not in ind_list.columns or "name" not in ind_list.columns:
        return {}
    name_lookup = dict(zip(ind_list["code"].astype(str), ind_list["name"].astype(str)))
    mapping: dict[str, str] = {}
    for csv_path in const_dir.glob("*.csv"):
        ind_name = name_lookup.get(csv_path.stem)
        if not ind_name:
            continue
        df = pd.read_csv(csv_path, dtype=str)
        if "code" not in df.columns:
            continue
        for code in df["code"].tolist():
            mapping.setdefault(str(code).zfill(6), ind_name)
    return mapping


def lookup_industry(stock_code: str, mapping: dict[str, str]) -> str:
    code = stock_code.zfill(6)
    if code in mapping:
        return mapping[code]
    return _fallback_individual_industry(code)


def _fallback_individual_industry(stock_code: str) -> str:
    import akshare as ak
    for attempt in range(2):
        try:
            df = ak.stock_individual_info_em(symbol=stock_code)
            row = dict(zip(df["item"], df["value"]))
            industry = row.get("行业") or row.get("所属行业")
            if industry:
                return str(industry)
            return "未知"
        except Exception:
            if attempt == 0:
                time.sleep(1.0)
    return "未知"
