import datetime as dt

import pandas as pd
import pytest

from mytrading.market_data import index_fetch
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore


@pytest.mark.parametrize("provider", ["mootdx", "akshare-em", "tencent", "akshare"])
def test_refresh_preserves_history_and_replaces_overlap(tmp_path, monkeypatch, provider):
    paths = MarketDataPaths(tmp_path / "data")
    params = dict(code="sh000001", paths=paths, prov=ProvenanceStore(paths.provenance_path))
    days = [dt.date(2026, 12, n) for n in (14, 15, 16)]
    old = pd.DataFrame({"date": days, "close": [10, 11, 12]})
    fresh = pd.DataFrame({"date": days[1:2], "close": [15]})
    monkeypatch.setattr(index_fetch, "_fetch_mootdx_index_daily", lambda **kw: old)
    index_fetch.fetch_index_daily(**params, start=str(days[0]), end=str(days[-1]))
    monkeypatch.setattr(index_fetch, "_fetch_mootdx_index_daily",
                        lambda **kw: fresh if provider == "mootdx" else None)
    monkeypatch.setattr(index_fetch, "_fetch_akshare_index_daily_em",
                        lambda **kw: fresh if provider == "akshare-em" else None)
    monkeypatch.setattr(index_fetch, "_fetch_tencent_index_daily",
                        lambda **kw: fresh if provider == "tencent" else None)
    monkeypatch.setattr(index_fetch, "_fetch_akshare_index_daily",
                        lambda **kw: fresh if provider == "akshare" else None)

    window, source = index_fetch.fetch_index_daily(
        **params, start=str(days[1]), end=str(days[1]), force_refresh=True,
    )
    assert source == provider
    assert window["close"].tolist() == [15]
    history, source = index_fetch.fetch_index_daily(**params, start=str(days[0]), end=str(days[-1]))
    assert source == "cache"
    assert history["date"].tolist() == days
    assert history["close"].tolist() == [10, 15, 12]
