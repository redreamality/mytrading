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
    prov = ProvenanceStore(path=paths.provenance_path)
    try:
        industries, _ = fetch_industry_list(paths=paths, prov=prov, force_refresh=force_refresh)
    except Exception as exc:
        index_path.write_text(json.dumps({"__error__": str(exc)}, ensure_ascii=False), encoding="utf-8")
        return {}

    mapping: dict[str, str] = {}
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
