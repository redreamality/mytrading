from __future__ import annotations

from pathlib import Path

import pandas as pd

from mytrading.market_data.kline_fetch import fetch_kline_batch, fetch_one_kline, load_failed_codes
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.schema import standardize_kline_df


def test_fetch_covering_end_prefers_sina_for_short_window_when_mootdx_skipped(monkeypatch) -> None:
    from mytrading.market_data import kline_source_selection as mod

    calls: list[str] = []
    target = standardize_kline_df(
        pd.DataFrame(
            {"date": ["2026-07-22"], "open": [1], "high": [1], "low": [1], "close": [1], "volume": [1]}
        )
    )

    def fake_sina(**_: object) -> pd.DataFrame:
        calls.append("sina")
        return target

    def fake_hist(**_: object) -> pd.DataFrame:
        calls.append("hist")
        return pd.DataFrame()

    monkeypatch.setattr(mod, "fetch_kline_sina_daily", fake_sina)
    monkeypatch.setattr(mod, "fetch_kline_akshare", fake_hist)
    df, source, reason = mod.fetch_covering_end(
        code="000001",
        start="20260720",
        end="20260722",
        adjust="qfq",
        end_date=pd.Timestamp("2026-07-22").date(),
        skip_mootdx=True,
    )
    assert len(df) == 1
    assert source == "akshare"
    assert reason == ""
    assert calls == ["sina"]


def test_fetch_one_kline_fails_when_source_misses_requested_end(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import kline_fetch as mod

    paths = MarketDataPaths(tmp_path / "data")
    prov = ProvenanceStore(paths.provenance_path)
    out_path = paths.kline_day_path(code="000001", adjust="qfq")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "date": ["2020-01-01", "2020-01-02"],
            "open": [1, 1],
            "high": [1, 1],
            "low": [1, 1],
            "close": [1, 1],
            "volume": [10, 10],
        }
    ).to_csv(out_path, index=False, encoding="utf-8-sig")

    stale = standardize_kline_df(
        pd.DataFrame(
            {
                "date": ["2020-01-02", "2020-01-03"],
                "open": [2, 2],
                "high": [2, 2],
                "low": [2, 2],
                "close": [2, 2],
                "volume": [20, 20],
            }
        )
    )
    monkeypatch.setattr(mod, "fetch_covering_end", lambda **_: (stale, None, "mootdx max_date=2020-01-03"))

    r = fetch_one_kline(
        code="000001",
        start="2020-01-01",
        end="2020-01-10",
        adjust="qfq",
        paths=paths,
        prov=prov,
        force_update=False,
        incremental=True,
        max_null_ratio=0.3,
        min_rows_threshold=1,
        verify_consistency=False,
    )
    cached = pd.read_csv(out_path, encoding="utf-8-sig")
    assert r.ok is False
    assert r.updated is False
    assert "requested end" in r.reason
    assert cached["date"].tolist() == ["2020-01-01", "2020-01-02"]
    assert load_failed_codes(paths) == ["000001"]


def test_fetch_kline_batch_skips_mootdx_when_probe_misses_end(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import kline_fetch as mod

    captured: list[bool] = []

    def fake_fetch_one(**kwargs: object):
        captured.append(bool(kwargs["skip_mootdx"]))
        return mod.FetchOneResult(code=str(kwargs["code"]), ok=True, source="akshare", updated=True, reason="updated")

    monkeypatch.setattr(mod, "source_covers_end", lambda **_: False)
    monkeypatch.setattr(mod, "fetch_one_kline", fake_fetch_one)
    results, failed = fetch_kline_batch(
        codes=["000001", "600000"],
        start="2020-01-01",
        end="2026-07-22",
        adjust="qfq",
        paths=MarketDataPaths(tmp_path / "data"),
        prov=ProvenanceStore(tmp_path / "data" / "meta" / "provenance.json"),
        workers=1,
        force_update=False,
        incremental=True,
        max_null_ratio=0.3,
        min_rows_threshold=1,
    )
    assert [r.code for r in results] == ["000001", "600000"]
    assert failed == []
    assert captured == [True, True]


def test_sync_kline_disables_per_stock_consistency_check(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import kline_fetch, mktcap
    from mytrading.market_data.scheduler_config import SyncConfig
    from mytrading.market_data.sync_kline import sync_kline

    captured: dict[str, object] = {}

    def fake_fetch_mktcap_snapshot(**_: object):
        return pd.DataFrame({"code": ["000001"], "mktcap": [10_000_000_000]}), "20260722", "cache"

    def fake_fetch_kline_batch(**kwargs: object):
        captured.update(kwargs)
        return [kline_fetch.FetchOneResult("000001", True, "akshare", True, "updated")], []

    monkeypatch.setattr(mktcap, "fetch_mktcap_snapshot", fake_fetch_mktcap_snapshot)
    monkeypatch.setattr(mktcap, "build_universe_from_mktcap", lambda **_: ["000001"])
    monkeypatch.setattr(kline_fetch, "fetch_kline_batch", fake_fetch_kline_batch)

    paths = MarketDataPaths(tmp_path / "data")
    result = sync_kline(paths, ProvenanceStore(paths.provenance_path), SyncConfig())

    assert result.success is True
    assert captured["verify_consistency"] is False
