from __future__ import annotations

from pathlib import Path

import pandas as pd

from mytrading.market_data.index_fetch import fetch_index_daily
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore


def test_fetch_index_daily_prefers_akshare_em_fallback(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import index_fetch as mod

    calls: list[str] = []

    monkeypatch.setattr(mod, "_fetch_mootdx_index_daily", lambda **_: None)

    def fake_em(**_: object) -> pd.DataFrame:
        calls.append("em")
        return pd.DataFrame(
            {
                "date": ["2026-09-08"],
                "open": [1.0],
                "high": [1.1],
                "low": [0.9],
                "close": [1.05],
                "volume": [100],
                "amount": [200],
            }
        )

    monkeypatch.setattr(mod, "_fetch_akshare_index_daily_em", fake_em)
    monkeypatch.setattr(mod, "_fetch_akshare_index_daily", lambda **_: (_ for _ in ()).throw(AssertionError("legacy should not be used")))

    paths = MarketDataPaths(tmp_path / "data")
    prov = ProvenanceStore(paths.provenance_path)

    df, source = fetch_index_daily(
        code="sh000001",
        start="2026-09-08",
        end="2026-09-08",
        paths=paths,
        prov=prov,
        force_refresh=True,
    )

    assert source == "akshare-em"
    assert calls == ["em"]
    assert df["date"].astype(str).tolist() == ["2026-09-08"]
    assert paths.index_path(code="sh000001").exists()


def test_fetch_index_daily_prefers_tencent_after_em_failure(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import index_fetch as mod

    calls: list[str] = []

    monkeypatch.setattr(mod, "_fetch_mootdx_index_daily", lambda **_: None)
    monkeypatch.setattr(mod, "_fetch_akshare_index_daily_em", lambda **_: None)

    def fake_tencent(**_: object) -> pd.DataFrame:
        calls.append("tencent")
        return pd.DataFrame(
            {
                "date": ["2026-09-08"],
                "open": [1.0],
                "close": [1.05],
                "high": [1.1],
                "low": [0.9],
                "amount": [200],
            }
        )

    monkeypatch.setattr(mod, "_fetch_tencent_index_daily", fake_tencent)
    monkeypatch.setattr(mod, "_fetch_akshare_index_daily", lambda **_: (_ for _ in ()).throw(AssertionError("legacy should not be used")))

    paths = MarketDataPaths(tmp_path / "data")
    prov = ProvenanceStore(paths.provenance_path)

    df, source = fetch_index_daily(
        code="sz399001",
        start="2026-09-08",
        end="2026-09-08",
        paths=paths,
        prov=prov,
        force_refresh=True,
    )

    assert source == "tencent"
    assert calls == ["tencent"]
    assert df["date"].astype(str).tolist() == ["2026-09-08"]
    assert paths.index_path(code="sz399001").exists()
