from __future__ import annotations

import os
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

