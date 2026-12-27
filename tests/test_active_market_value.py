from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from mytrading import cli_main as mytrading_cli
from mytrading.market_data.active_market_codec import (
    encode_typed_map,
    encode_varint,
    typed_map_int,
    typed_map_string,
    wrapper_bytes_field,
)
from mytrading.market_data.active_market_protocol import (
    action_from_frame,
    build_kline_query_frame,
    decode_kline_frame,
)
from mytrading.market_data.active_market_regime import (
    build_active_market_regime_state,
    update_active_market_regime_state,
)
from mytrading.market_data.active_market_value import fetch_active_market_value_daily
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore
from mytrading.market_data.scheduler_config import SyncConfig


def test_0amv_protocol_decodes_daily_kline_response() -> None:
    frame = _response_frame(
        [
            {
                1: 20260623,
                2: 2598493,
                3: 2560981,
                4: 2658903,
                5: 2543597,
                6: 151693197312,
                7: 3440492150784,
            }
        ]
    )

    metadata, rows = decode_kline_frame(frame)

    assert metadata["action"] == "ez08.zntr.hq.kline.p"
    assert rows[0]["date"] == 20260623
    assert rows[0]["open"] == 2598.493
    assert rows[0]["high"] == 2658.903
    assert rows[0]["low"] == 2543.597
    assert rows[0]["close"] == 2560.981


def test_0amv_query_frame_uses_private_kline_action() -> None:
    frame = build_kline_query_frame(num=-550)

    assert frame.startswith(b"\xfe")
    assert action_from_frame(frame) == "ez08.zntr.hq.kline.q"


def test_fetch_active_market_value_merges_latest_into_cache(monkeypatch, tmp_path: Path) -> None:
    paths = MarketDataPaths(tmp_path / "data")
    prov = ProvenanceStore(paths.provenance_path)
    paths.active_market_value_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [{"date": "2026-06-22", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 10, "amount": 20}]
    ).to_csv(paths.active_market_value_daily_path, index=False, encoding="utf-8-sig")

    monkeypatch.setattr(
        "mytrading.market_data.active_market_value.fetch_latest_0amv_daily",
        lambda **_: (
            {"remote": "127.0.0.1", "action": "ez08.zntr.hq.kline.p"},
            [_latest_row()],
        ),
    )

    df, source = fetch_active_market_value_daily(paths=paths, prov=prov)

    assert source == "0amv-private-tcp"
    assert df["date"].astype(str).tolist() == ["2026-06-22", "2026-06-23"]
    assert paths.active_market_value_metadata_path.exists()
    assert paths.active_market_value_state_path.exists()
    provenance = json.loads(paths.provenance_path.read_text(encoding="utf-8"))
    assert provenance["active_market_value/0AMV/day"]["max_date"] == "2026-06-23"


def test_fetch_active_market_value_backfills_when_latest_skips_dates(monkeypatch, tmp_path: Path) -> None:
    paths = MarketDataPaths(tmp_path / "data")
    prov = ProvenanceStore(paths.provenance_path)
    paths.active_market_value_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [{"date": "2026-06-23", "open": 100, "high": 100, "low": 100, "close": 100, "volume": 1, "amount": 1}]
    ).to_csv(paths.active_market_value_daily_path, index=False, encoding="utf-8-sig")
    history_called = {"value": False}

    monkeypatch.setattr(
        "mytrading.market_data.active_market_value.fetch_latest_0amv_daily",
        lambda **_: ({"remote": "127.0.0.1"}, [_row("20260626", 2593.302)]),
    )

    def fake_history(**_: object):
        history_called["value"] = True
        return (
            {"remote": "127.0.0.1"},
            [
                _row("20260623", 2560.981),
                _row("20260624", 2620.000),
                _row("20260625", 2656.700),
                _row("20260626", 2593.302),
            ],
        )

    monkeypatch.setattr("mytrading.market_data.active_market_value.fetch_0amv_daily_history", fake_history)

    df, _source = fetch_active_market_value_daily(paths=paths, prov=prov)
    state = json.loads(paths.active_market_value_state_path.read_text(encoding="utf-8"))

    assert history_called["value"] is True
    assert df["date"].astype(str).tolist() == ["2026-06-23", "2026-06-24", "2026-06-25", "2026-06-26"]
    assert state["regime"] == "bear"
    assert state["regime_started_on"] == "2026-06-26"
    assert round(state["change_pct"], 4) == -0.0239


def test_gap_repair_preserves_older_cache_and_rejects_empty_probe(monkeypatch, tmp_path: Path) -> None:
    import pytest
    from mytrading.market_data import active_market_value as market

    paths = MarketDataPaths(tmp_path / "data")
    prov = ProvenanceStore(paths.provenance_path)
    paths.active_market_value_dir.mkdir(parents=True, exist_ok=True)
    path = paths.active_market_value_daily_path
    pd.DataFrame([_row("20261204", 1478), _row("20261207", 1445)]).to_csv(path, index=False)
    rows = [_row("20261207", 1445), _row("20261208", 1450), _row("20261209", 1451)]
    monkeypatch.setattr(market, "fetch_latest_0amv_daily", lambda **_: ({}, rows[-1:]))
    monkeypatch.setattr(market, "fetch_0amv_daily_history", lambda **_: ({}, rows))
    df, _ = fetch_active_market_value_daily(paths=paths, prov=prov)
    assert df.close.tolist() == [1478, 1445, 1450, 1451]
    before = path.read_bytes()
    monkeypatch.setattr(market, "fetch_latest_0amv_daily", lambda **_: ({}, []))
    with pytest.raises(RuntimeError, match="no daily rows"):
        fetch_active_market_value_daily(paths=paths, prov=prov)
    assert path.read_bytes() == before


def test_fetch_active_market_cli_writes_daily_file(monkeypatch, tmp_path: Path, capsys) -> None:
    paths = MarketDataPaths(tmp_path / "data")
    paths.active_market_value_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [{"date": "2026-06-22", "open": 100, "high": 100, "low": 100, "close": 100, "volume": 1, "amount": 1}]
    ).to_csv(paths.active_market_value_daily_path, index=False, encoding="utf-8-sig")
    monkeypatch.setattr(
        "mytrading.market_data.active_market_value.fetch_latest_0amv_daily",
        lambda **_: (
            {"remote": "127.0.0.1", "action": "ez08.zntr.hq.kline.p"},
            [_latest_row()],
        ),
    )

    code = mytrading_cli.main(["data", "fetch-active-market", "--data-root", str(tmp_path / "data")])

    df = pd.read_csv(paths.active_market_value_daily_path, encoding="utf-8-sig")
    output = capsys.readouterr().out
    assert code == 0
    assert df["date"].tolist() == ["2026-06-22", "2026-06-23"]
    assert float(df.iloc[-1]["close"]) == 2560.981
    assert "regime=多头区间" in output


def test_active_market_regime_state_keeps_interval_until_next_signal() -> None:
    state = build_active_market_regime_state(
        pd.DataFrame(
            {
                "date": pd.date_range("2026-01-01", periods=5, freq="D").date,
                "close": [100.0, 105.0, 103.0, 100.0, 101.0],
            }
        )
    )

    assert state.date == "2026-01-05"
    assert state.regime == "bear"
    assert state.regime_started_on == "2026-01-04"
    assert state.signal == "hold"
    assert round(state.change_pct or 0.0, 4) == 0.01


def test_sync_active_market_value_reports_latest_data_and_regime(monkeypatch, tmp_path: Path) -> None:
    from mytrading.market_data import sync_active_market_value as mod

    paths = MarketDataPaths(tmp_path / "data")
    prov = ProvenanceStore(paths.provenance_path)
    df = pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=4, freq="D").date,
            "open": [100.0, 100.0, 105.0, 103.0],
            "high": [100.0, 106.0, 105.0, 103.0],
            "low": [99.0, 100.0, 102.0, 99.0],
            "close": [100.0, 105.0, 103.0, 100.0],
            "volume": [1, 1, 1, 1],
            "amount": [1, 1, 1, 1],
        }
    )
    update_active_market_regime_state(paths=paths, df=df)
    monkeypatch.setattr(mod, "fetch_active_market_value_daily", lambda **_: (df, "0amv-private-tcp"))

    result = mod.sync_active_market_value(paths, prov, SyncConfig())

    assert result.success is True
    assert "latest=2026-01-04" in result.message
    assert "active_market date=2026-01-04" in result.message
    assert "change=-2.91%" in result.message
    assert "regime=空头区间" in result.message


def _response_frame(records: list[dict[int, int]], *, decm: int = 3) -> bytes:
    record_blob = _record_list(records)
    payload = encode_typed_map(
        [
            ("secucode", typed_map_string("Z_SK0AMV")),
            ("period", typed_map_string("day")),
            ("decm", typed_map_int(decm)),
            ("list", bytes([0x0D]) + encode_varint(len(record_blob)) + record_blob),
        ]
    )
    body = b"\xc9\x01" + wrapper_bytes_field(3, b"ez08.zntr.hq.kline.p") + wrapper_bytes_field(8, payload)
    return b"\xfe" + len(body).to_bytes(4, "big") + body


def _record_list(records: list[dict[int, int]]) -> bytes:
    out = bytearray(encode_varint(len(records)))
    for fields in records:
        record = bytearray(b"\xc9\x01")
        for field, value in fields.items():
            record += encode_varint((field << 3) | 0) + encode_varint(value)
        out += encode_varint(len(record)) + record
    return bytes(out)


def _latest_row() -> dict[str, float | int]:
    return {
        "date": 20260623,
        "open": 2598.493,
        "high": 2658.903,
        "low": 2543.597,
        "close": 2560.981,
        "volume": 151693197312,
        "amount": 3440492150784,
    }


def _row(date: str, close: float) -> dict[str, float | int]:
    return {
        "date": int(date),
        "open": close,
        "high": close,
        "low": close,
        "close": close,
        "volume": 1,
        "amount": 1,
    }
