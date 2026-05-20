from __future__ import annotations

import os
import sys
import types
from pathlib import Path

import pandas as pd

from mytrading.market_data.kline_fetch import fetch_one_kline, load_failed_codes, parse_date
from mytrading.market_data.paths import DATA_ROOT_ENV, MarketDataPaths, default_data_root
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.schema import standardize_kline_df


def test_default_data_root_env_override(monkeypatch) -> None:
    monkeypatch.delenv(DATA_ROOT_ENV, raising=False)
    assert default_data_root() == Path("data")

    monkeypatch.setenv(DATA_ROOT_ENV, "X:/my/data")
    assert default_data_root() == Path("X:/my/data")


def test_standardize_kline_df_sorts_and_dedupes() -> None:
    raw = pd.DataFrame(
        {
            "date": ["2020-01-02", "2020-01-01", "2020-01-01"],
            "open": [1, 1, 9],
            "high": [1, 1, 9],
            "low": [1, 1, 9],
            "close": [1, 1, 9],
            "vol": [10, 10, 99],
        }
    )
    df = standardize_kline_df(raw)
    assert df["date"].tolist() == [parse_date("2020-01-01"), parse_date("2020-01-02")]
    # keep last duplicate
    assert float(df.iloc[0]["close"]) == 9.0
    assert "volume" in df.columns


def test_standardize_kline_df_preserves_optional_fields() -> None:
    raw = pd.DataFrame(
        {
            "date": ["2020-01-01"],
            "open": [1],
            "high": [1],
            "low": [1],
            "close": [1],
            "volume": [10],
            "amount": ["12345.6"],
            "turnover_rate": ["1.23"],
            "free_float_shares": ["1000000"],
        }
    )
    df = standardize_kline_df(raw)
    assert df.columns.tolist() == [
        "date",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "turnover_rate",
        "free_float_shares",
    ]
    assert float(df.iloc[0]["amount"]) == 12345.6


def test_fetch_kline_akshare_maps_amount_and_turnover(monkeypatch) -> None:
    from mytrading.market_data.kline_sources import fetch_kline_akshare

    def fake_hist(**_: object) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "日期": ["2020-01-01"],
                "开盘": [1],
                "最高": [2],
                "最低": [1],
                "收盘": [2],
                "成交量": [10],
                "成交额": [12345.6],
                "换手率": [1.23],
            }
        )

    monkeypatch.setitem(sys.modules, "akshare", types.SimpleNamespace(stock_zh_a_hist=fake_hist))
    df = fetch_kline_akshare(code="1", start="20200101", end="20200101", adjust="qfq")
    assert float(df.iloc[0]["amount"]) == 12345.6
    assert float(df.iloc[0]["turnover_rate"]) == 1.23


def test_fetch_kline_akshare_falls_back_when_hist_is_empty(monkeypatch) -> None:
    from mytrading.market_data import kline_sources as mod

    def fake_daily(**_: object) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "date": ["2020-01-01"],
                "open": [1],
                "high": [2],
                "low": [1],
                "close": [2],
                "volume": [1000],
            }
        )

    monkeypatch.setitem(sys.modules, "akshare", types.SimpleNamespace(stock_zh_a_hist=lambda **_: pd.DataFrame()))
    monkeypatch.setattr(mod, "fetch_kline_sina_daily", fake_daily)
    df = mod.fetch_kline_akshare(code="000001", start="20200101", end="20200101", adjust="none")
    assert float(df.iloc[0]["close"]) == 2.0


def test_fetch_kline_eastmoney_parses_amount_and_turnover(monkeypatch) -> None:
    import requests

    from mytrading.market_data.kline_sources import fetch_kline_eastmoney

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"data": {"klines": ["2020-01-01,1,2,3,0.5,10,12345.6,1.0,2.0,0.1,1.23"]}}

    def fake_get(*_: object, **__: object) -> FakeResponse:
        return FakeResponse()

    monkeypatch.setattr(requests, "get", fake_get)
    df = fetch_kline_eastmoney(code="000001", start="20200101", end="20200101", adjust="qfq")
    assert float(df.iloc[0]["amount"]) == 12345.6
    assert float(df.iloc[0]["turnover_rate"]) == 1.23
    assert float(df.iloc[0]["high"]) == 3.0


def test_fetch_kline_sina_daily_normalizes_turnover_and_volume(monkeypatch) -> None:
    from mytrading.market_data.kline_sources import fetch_kline_sina_daily

    captured: dict[str, str] = {}

    def fake_daily(**_: object) -> pd.DataFrame:
        captured["symbol"] = str(_.get("symbol"))
        return pd.DataFrame(
            {
                "date": ["2020-01-01"],
                "open": [1],
                "high": [2],
                "low": [1],
                "close": [2],
                "volume": [1000],
                "amount": [12345.6],
                "turnover": [0.0123],
            }
        )

    monkeypatch.setitem(sys.modules, "akshare", types.SimpleNamespace(stock_zh_a_daily=fake_daily))
    df = fetch_kline_sina_daily(code="000001", start="20200101", end="20200101", adjust="qfq")
    assert captured["symbol"] == "sz000001"
    assert float(df.iloc[0]["volume"]) == 10.0
    assert float(df.iloc[0]["turnover_rate"]) == 1.23


def test_fetch_kline_sina_daily_uses_bj_prefix_for_bse(monkeypatch) -> None:
    from mytrading.market_data.kline_sources import fetch_kline_sina_daily

    captured: dict[str, str] = {}

    def fake_daily(**kwargs: object) -> pd.DataFrame:
        captured["symbol"] = str(kwargs.get("symbol"))
        return pd.DataFrame(
            {"date": ["2020-01-01"], "open": [1], "high": [1], "low": [1], "close": [1], "volume": [1]}
        )

    monkeypatch.setitem(sys.modules, "akshare", types.SimpleNamespace(stock_zh_a_daily=fake_daily))
    fetch_kline_sina_daily(code="920992", start="20200101", end="20200101", adjust="none")
    assert captured["symbol"] == "bj920992"


def test_enrich_one_kline_merges_market_fields_and_free_float(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import kline_enrichment as mod

    paths = MarketDataPaths(tmp_path / "data")
    out_path = paths.kline_day_path(code="000001", adjust="qfq")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "date": ["2025-09-29", "2025-10-01"],
            "open": [1, 1],
            "high": [1, 1],
            "low": [1, 1],
            "close": [1, 1],
            "volume": [10, 10],
        }
    ).to_csv(out_path, index=False, encoding="utf-8-sig")
    paths.financial_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {"code": ["000001"], "report_date": ["20250930"], "float_a_shares": [123000.0]}
    ).to_csv(paths.financial_report_path(report_date="20250930"), index=False, encoding="utf-8-sig")

    def fake_fetch(**_: object) -> pd.DataFrame:
        return standardize_kline_df(
            pd.DataFrame(
                {
                    "date": ["2025-09-29", "2025-10-01"],
                    "open": [1, 1],
                    "high": [1, 1],
                    "low": [1, 1],
                    "close": [1, 1],
                    "volume": [10, 10],
                    "amount": [1000, 2000],
                    "turnover_rate": [1.1, 2.2],
                }
            )
        )

    monkeypatch.setattr(mod, "fetch_kline_sina_daily", fake_fetch)
    result = mod.enrich_one_kline(code="000001", paths=paths, adjust="qfq")
    merged = pd.read_csv(out_path, encoding="utf-8-sig")
    assert result.updated is True
    assert merged["amount"].tolist() == [1000, 2000]
    assert merged["turnover_rate"].tolist() == [1.1, 2.2]
    assert pd.isna(merged.loc[0, "free_float_shares"])
    assert float(merged.loc[1, "free_float_shares"]) == 123000.0


def test_enrich_one_kline_reports_market_fetch_failure(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import kline_enrichment as mod

    paths = MarketDataPaths(tmp_path / "data")
    out_path = paths.kline_day_path(code="000001", adjust="qfq")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "date": ["2025-10-01"],
            "open": [1],
            "high": [1],
            "low": [1],
            "close": [1],
            "volume": [10],
        }
    ).to_csv(out_path, index=False, encoding="utf-8-sig")

    monkeypatch.setattr(mod, "fetch_kline_sina_daily", lambda **_: (_ for _ in ()).throw(ConnectionError("closed")))
    result = mod.enrich_one_kline(code="000001", paths=paths, adjust="qfq")
    assert result.ok is False
    assert result.updated is False
    assert "market fetch failed" in result.reason


def test_fetch_one_kline_cache_hit(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    out_path = paths.kline_day_path(code="000001", adjust="qfq")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        {
            "date": ["2020-01-01", "2020-01-02"],
            "open": [1, 1],
            "high": [1, 1],
            "low": [1, 1],
            "close": [1, 1],
            "volume": [10, 10],
        }
    )
    df.to_csv(out_path, index=False, encoding="utf-8-sig")

    r = fetch_one_kline(
        code="000001",
        start="2020-01-01",
        end="2020-01-02",
        adjust="qfq",
        paths=paths,
        prov=prov,
        force_update=False,
        incremental=True,
        max_null_ratio=0.3,
        min_rows_threshold=1,
    )
    assert r.ok is True
    assert r.source == "cache"
    assert r.updated is False
    assert load_failed_codes(paths) == []


def test_fetch_one_kline_incremental_merges(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import kline_fetch as mod

    data_root = tmp_path / "data"
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    out_path = paths.kline_day_path(code="000001", adjust="qfq")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    old = pd.DataFrame(
        {
            "date": ["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04", "2020-01-05"],
            "open": [1, 1, 1, 1, 1],
            "high": [1, 1, 1, 1, 1],
            "low": [1, 1, 1, 1, 1],
            "close": [1, 1, 1, 1, 1],
            "volume": [10, 10, 10, 10, 10],
        }
    )
    old.to_csv(out_path, index=False, encoding="utf-8-sig")

    captured: dict[str, str] = {}

    def fake_mootdx(*, code: str, start: str, end: str, adjust: str) -> pd.DataFrame:
        captured["start"] = start
        captured["end"] = end
        # return overlap starting 2020-01-04
        new = pd.DataFrame(
            {
                "date": [
                    "2020-01-04",
                    "2020-01-05",
                    "2020-01-06",
                    "2020-01-07",
                    "2020-01-08",
                    "2020-01-09",
                    "2020-01-10",
                ],
                "open": [2] * 7,
                "high": [2] * 7,
                "low": [2] * 7,
                "close": [2] * 7,
                "volume": [20] * 7,
            }
        )
        return standardize_kline_df(new)

    monkeypatch.setattr(mod, "fetch_kline_mootdx", fake_mootdx)
    monkeypatch.setattr(mod, "fetch_kline_akshare", lambda **_: pd.DataFrame())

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
    )
    assert r.ok is True
    assert captured["start"] == "20200104"  # last_date - 1 day
    merged = pd.read_csv(out_path, encoding="utf-8-sig")
    merged_dates = merged["date"].tolist()
    assert merged_dates[0] == "2020-01-01"
    assert merged_dates[-1] == "2020-01-10"
    assert len(merged_dates) == 10


def test_failed_list_written_on_empty_fetch(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import kline_fetch as mod

    data_root = tmp_path / "data"
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    monkeypatch.setattr(mod, "fetch_kline_mootdx", lambda **_: pd.DataFrame())
    monkeypatch.setattr(mod, "fetch_kline_akshare", lambda **_: pd.DataFrame())

    r = fetch_one_kline(
        code="000001",
        start="2020-01-01",
        end="2020-01-02",
        adjust="qfq",
        paths=paths,
        prov=prov,
        force_update=False,
        incremental=True,
        max_null_ratio=0.3,
        min_rows_threshold=1,
    )
    assert r.ok is False
    assert load_failed_codes(paths) == ["000001"]
